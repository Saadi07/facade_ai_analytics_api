from fastapi import HTTPException
from bson import ObjectId
from config.database import get_mongo_db
from datetime import datetime, timedelta
from bson import ObjectId
from shapely.geometry import Point
from shapely.ops import cascaded_union
from geographiclib.geodesic import Geodesic
from shapely.ops import cascaded_union
from shapely.geometry import Polygon
import matplotlib.pyplot as plt

db = get_mongo_db()

def get_fault_categories(client_id: str, building_id: str):
    try:
        if not client_id or not building_id:
            raise HTTPException(status_code=400, detail="Client ID and Building ID must be provided.")

        building = db.buildings.find_one({"client_id": ObjectId(client_id)})
        if not building:
            raise HTTPException(status_code=404, detail="Building not found for the provided client ID.")

        if str(building["_id"]) != building_id:
            raise HTTPException(status_code=400, detail="Provided building ID does not match the building associated with the client ID.")

        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=200)
        start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)

        # Aggregation pipeline
        pipeline = [
            {"$match": {
                "buildingId": ObjectId(building_id),
                "macAddress": {"$exists": True}
            }},
            {"$lookup": {
                "from": "images",
                "let": {"macAddress": "$macAddress"},
                "pipeline": [
                    {"$match": {
                        "$expr": {
                            "$and": [
                                {"$eq": ["$macAddress", "$$macAddress"]},
                                {"$eq": ["$status", "NR"]},
                                {"$gte": ["$createdAt", start_date]},
                                {"$lt": ["$createdAt", end_date]}
                            ]
                        }
                    }},
                    {"$project": {
                        "_id": 0,
                        "predictions": {
                            "$filter": {
                                "input": "$predictions",
                                "as": "prediction",
                                "cond": {"$eq": ["$$prediction.status", True]}
                            }
                        }
                    }},
                    {"$unwind": "$predictions"},
                    {"$project": {"pred_classes": "$predictions.pred_classes"}}
                ],
                "as": "images"
            }},
            {"$unwind": "$images"},
            {"$group": {
                "_id": "$images.pred_classes",
                "count": {"$sum": 1}
            }},
            {"$project": {
                "_id": 0,
                "pred_classes": "$_id",
                "count": 1
            }}
        ]

        device_fault_categories = {}
        building_fault_categories = {}  # Initialize building fault categories
        devices = list(db.devices.find({"buildingId": ObjectId(building_id)}))
        for device in devices:
            mac_address = device.get("macAddress")
            if not mac_address:
                continue
            device_categories = list(db.devices.aggregate(pipeline))
            device_fault_categories[mac_address] = {result["pred_classes"]: result["count"] for result in device_categories}
            for category, count in device_fault_categories[mac_address].items():
                building_fault_categories[category] = building_fault_categories.get(category, 0) + count

        if not building_fault_categories:
            raise HTTPException(status_code=404, detail="No fault categories found for the specified period.")

        devices_data = [{"macAddress": mac_address, "fault_categories": device_fault_categories[mac_address]} for mac_address in device_fault_categories]

        return {"devices": devices_data, "building_fault_categories": building_fault_categories}

    except HTTPException as http_exception:
        raise http_exception
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")


def faults_found_per_month(client_id: str, building_id: str):
    try:
        # Fetch the building document based on the provided client_id
        building = db.buildings.find_one({"client_id": ObjectId(client_id)})
        if not building:
            raise HTTPException(status_code=404, detail="Building not found for the provided client ID.")

        # Check if the provided building_id matches the building associated with the client ID
        if str(building["_id"]) != building_id:
            raise HTTPException(status_code=400, detail="Building ID does not match the building associated with the client ID.")

        # Determine the start and end dates for the current month
        current_date = datetime.utcnow()
        end_date = current_date
        start_date = end_date - timedelta(days=200)
        # start_date = datetime(current_date.year, current_date.month, 1)
        
        # Aggregate pipeline to calculate faults per month
        pipeline = [
            {"$match": {"buildingId": ObjectId(building_id)}},
            {"$lookup": {
                "from": "images",
                "let": {"macAddress": "$macAddress"},
                "pipeline": [
                    {"$match": {
                        "$expr": {
                            "$and": [
                                {"$eq": ["$macAddress", "$$macAddress"]},
                                {"$eq": ["$status", "NR"]},
                                {"$gte": ["$createdAt", start_date]},
                                {"$lt": ["$createdAt", end_date]}
                            ]
                        }
                    }},
                    {"$project": {
                        "_id": 0,
                        "month": {"$dateToString": {"format": "%Y-%m", "date": "$createdAt"}},
                        "faultCount": {"$size": {"$ifNull": ["$predictions", []]}}
                    }}
                ],
                "as": "images"
            }},
            {"$unwind": "$images"},
            {"$group": {
                "_id": "$macAddress",
                "total_faults": {"$sum": "$images.faultCount"}
            }}
        ]

        # Execute the aggregation pipeline
        devices_data = list(db.devices.aggregate(pipeline))

        if not devices_data:
            raise HTTPException(status_code=404, detail="No faults found for the specified period.")

        # Transform the devices_data to match the desired output format
        transformed_devices_data = []
        for device in devices_data:
            transformed_devices_data.append({
                "macAddress": device["_id"],
                "total_faults": {start_date.strftime("%Y-%m"): device["total_faults"]}
            })

        # Calculate collective building faults by summing faults of all devices for the current month
        collective_building_faults = sum(device["total_faults"] for device in devices_data)

        return {"devices": transformed_devices_data, "total_building_faults": collective_building_faults}

    except HTTPException as http_exception:
        raise http_exception
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")


def calculate_leak_probability(client_id: str, building_id: str):
    try:
        if not client_id or not building_id:
            raise HTTPException(status_code=400, detail="Client ID and Building ID must be provided.")

        building = db.buildings.find_one({"client_id": ObjectId(client_id)})
        if not building:
            raise HTTPException(status_code=404, detail="Building not found for the provided client ID.")

        if str(building["_id"]) != building_id:
            raise HTTPException(status_code=400, detail="Provided building ID does not match the building associated with the client ID.")

        devices = list(db.devices.find({"buildingId": ObjectId(building_id)}))
        if not devices:
            raise HTTPException(status_code=404, detail="No devices found for the provided building ID.")
        
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=200)
        device_results = []

        total_leak_probability = 5.0
        total_fault_count = 0

        for device in devices:
            mac_address = device.get("macAddress")
            if not mac_address:
                continue 

            images = list(db.images.find({
                "macAddress": mac_address,
                "createdAt": {"$gte": start_date, "$lt": end_date},
                "status": "R"
            }))

            if not images:
                device_results.append({"macAddress": mac_address, "message": "No images found"})
                continue

            leak_probability = 5.0  # Starting probability for each device
            for image in images:
                predictions = image.get("predictions", [])
                for prediction in predictions:
                    fault_type = prediction.get("pred_classes")
                    if prediction.get("status", False) and fault_type in ["Gasket short", "defective mastic"]:
                        repaired_at = prediction.get("repaired_at")
                        if repaired_at and isinstance(repaired_at, datetime) and start_date <= repaired_at <= end_date:
                            continue
                        leak_probability += 0.5
                        total_fault_count += 1

            device_results.append({"macAddress": mac_address, "leak_probability": min(leak_probability, 100.0)})

        if total_fault_count > 0:
            total_leak_probability += 0.5 * total_fault_count
        building_leak_probability = min(total_leak_probability, 100.0)

        return {
            "devices": device_results,
            "building_leak_probability": building_leak_probability
        }

    except HTTPException as http_exception:
        raise http_exception
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")



def calculate_device_health(client_id: str, building_id: str):
    try:
        if not client_id or not building_id:
            raise HTTPException(status_code=400, detail="Client ID and Building ID must be provided.")

        building = db.buildings.find_one({"client_id": ObjectId(client_id)})
        if not building:
            raise HTTPException(status_code=404, detail="Building not found for the provided client ID.")

        if str(building["_id"]) != building_id:
            raise HTTPException(status_code=400, detail="Provided building ID does not match the building associated with the client ID.")

        devices = list(db.devices.find({"buildingId": ObjectId(building_id)}))  # Convert cursor to list
        if len(devices) == 0:
            raise HTTPException(status_code=404, detail="No devices found for the provided building ID.")
        
        device_health_list = []  # List to store device health info
        building_fault_counts = {"urgent": 0, "primary": 0, "secondary": 0}  # Initialize fault counts for the building
        
        start_date = datetime.utcnow() - timedelta(days=200)
        start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)
        
        urgent_fault_types = ["Glass-Fracture", "Stonework-Fracture", "Mech-Missing"]
        primary_fault_types = ["GU-Shattered", "Gasket short"]
        secondary_fault_types = ["Glass-Shell", "Mech-Corrosion", "Mech-NFE", "Steelwork-Corrosion"]

        for device in devices:
            mac_address = device.get("macAddress")
            if not mac_address:
                raise HTTPException(status_code=404, detail="No macAddress found for a device.")

            total_faults = 0
            total_urgent_faults = 0
            total_primary_faults = 0
            total_secondary_faults = 0

            images = db.images.find({
                "macAddress": mac_address,
                "createdAt": {"$gte": start_date},
                "status": "R"
            })

            for image in images:
                predictions = image.get("predictions", [])
                for prediction in predictions:
                    fault_type = prediction.get("pred_classes")
                    if fault_type in urgent_fault_types:
                        total_urgent_faults += 1
                        building_fault_counts["urgent"] += 1
                    elif fault_type in primary_fault_types:
                        total_primary_faults += 1
                        building_fault_counts["primary"] += 1
                    elif fault_type in secondary_fault_types:
                        total_secondary_faults += 1
                        building_fault_counts["secondary"] += 1

            total_faults = total_urgent_faults + total_primary_faults + total_secondary_faults
            # print("URGENT",total_urgent_faults)
            # print("SECONDARY",total_secondary_faults)
            # print("PRIMARY",total_primary_faults)

            if total_faults == 0:
                device_health = 100  # No faults, 100% health
            else:
                urgent_percentage = (total_urgent_faults / total_faults) * 100
                primary_percentage = (total_primary_faults / total_faults) * 100
                secondary_percentage = (total_secondary_faults / total_faults) * 100
                device_health = 100 - (urgent_percentage * 0.1 + primary_percentage * 0.01 + secondary_percentage * 0.001)

            device_health_list.append({"macAddress": mac_address, "health": device_health})

        total_building_faults = building_fault_counts["urgent"] + building_fault_counts["primary"] + building_fault_counts["secondary"]
        if total_building_faults == 0:
            building_health = 100
        else:
            building_urgent_percentage = (building_fault_counts["urgent"] / total_building_faults) * 100
            building_primary_percentage = (building_fault_counts["primary"] / total_building_faults) * 100
            building_secondary_percentage = (building_fault_counts["secondary"] / total_building_faults) * 100
            building_health = 100 - (building_urgent_percentage * 0.1 + building_primary_percentage * 0.01 + building_secondary_percentage * 0.001)

        return {"devices": device_health_list, "facade-health": building_health}

    except HTTPException as http_exception:
        raise http_exception
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")





    
# def calculate_building_area(building_geometry):
#     polygon = Polygon(building_geometry['coordinates'][0])
#     return polygon.area

# def fetch_gnss_data(building_id):
#     if db.devices.count_documents({"buildingId": ObjectId(building_id)}) == 0:
#         raise HTTPException(status_code=404, detail="No devices found for the provided building ID.")

#     all_longitude = []
#     all_latitude = []
#     all_altitude = []

#     devices = db.devices.find({"buildingId": ObjectId(building_id)})
#     for device in devices:
#         mac_address = device.get("macAddress")
#         if not mac_address:
#             raise HTTPException(status_code=404, detail="No macAddress found for a device.")

#         cursor = db.images.find({'macAddress': mac_address}, 
#                                 {'_id': 0, 'sensorData.coordinates': 1, 'sensorData.altitude': 1})

#         for doc in cursor:
#             sensor_data = doc.get('sensorData', {})
#             coordinates = sensor_data.get('coordinates')
#             if not coordinates:
#                 print("Warning: No coordinates found in document:", doc)
#                 continue
#             lat_lon = coordinates.split(',')
#             if len(lat_lon) != 2:
#                 print("Warning: Invalid format for coordinates:", coordinates)
#                 continue
#             latitude_parts = lat_lon[0].strip().split()
#             longitude_parts = lat_lon[1].strip().split()
#             if len(latitude_parts) != 1 or len(longitude_parts) not in [1, 2]:
#                 print("Warning: Invalid format for coordinates:", coordinates)
#                 continue
#             try:
#                 latitude = float(latitude_parts[0])
#                 longitude = float(longitude_parts[0])
#                 if len(longitude_parts) == 2:
#                     longitude += float(longitude_parts[1]) / 60
#                 # Check if latitude and longitude are within valid range
#                 if -90 <= latitude <= 90 and -180 <= longitude <= 180:
#                     all_longitude.append(longitude)
#                     all_latitude.append(latitude)
#                     all_altitude.append(sensor_data.get('altitude', None))
#                 else:
#                     print("Warning: Latitude or longitude out of range:", coordinates)
#             except ValueError:
#                 print("Warning: Invalid latitude or longitude value:", coordinates)

#     return all_longitude, all_latitude, all_altitude

# def calculate_area(all_longitude, all_latitude):
#     geod = Geodesic.WGS84
#     points = [(lat, lon) for lat, lon in zip(all_latitude, all_longitude)]
#     if len(points) < 3:
#         return 0.0

#     poly = geod.Polygon()
#     for lat, lon in points:
#         poly.AddPoint(lat, lon)

#     num, perimeter, area = poly.Compute(False, True)

#     return abs(area)

# def calculate_coverage_percentage(client_id: str, building_id: str):
#     try:
#         if not client_id or not building_id:
#             raise HTTPException(status_code=400, detail="Client ID and Building ID must be provided.")

#         # Hardcoded building geometry (for testing purposes)
#         building_geometry = {
#             "type": "Polygon",
#             "coordinates": [[
#                 [10, 10], [10, 10], [10, 10], [10, 0], [0, 0]
#             ]]
#         }

#         # Calculate the total area of the building
#         total_building_area = calculate_building_area(building_geometry)

#         # Fetch GNSS data
#         all_longitude, all_latitude, _ = fetch_gnss_data(building_id)

#         # Calculate the area coverage using latitude and longitude points
#         coverage_area = calculate_area(all_longitude, all_latitude)

#         # Calculate the percentage of the building area covered by GNSS data
#         coverage_percentage = (coverage_area / total_building_area) * 100
        
#         return coverage_percentage

#     except HTTPException as http_exception:
#         raise http_exception
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")