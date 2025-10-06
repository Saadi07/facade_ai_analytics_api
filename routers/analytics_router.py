from fastapi import APIRouter, HTTPException , Depends
from bson import ObjectId
from middlewares.auth import authentication
from services.analytics_service import *

analytics_router = APIRouter()

@analytics_router.get("/fault_categories")
def get_fault_categories_route(client_id: str, building_id: str):
    try:
        if not ObjectId.is_valid(client_id) or not ObjectId.is_valid(building_id):
            raise HTTPException(status_code=400, detail="Invalid client ID or building ID format. Please provide valid ObjectIds.")

        pred_class_counts = get_fault_categories(client_id, building_id)

        return pred_class_counts

    except HTTPException as http_exception:
        raise http_exception
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")



@analytics_router.get("/faults_found_per_month")
def get_faults_found_per_month(client_id: str, building_id: str):
    try:
        if not ObjectId.is_valid(client_id) or not ObjectId.is_valid(building_id):
            raise HTTPException(status_code=400, detail="Invalid client ID or building ID format. Please provide valid ObjectIds.")
         
        faults_per_month = faults_found_per_month(client_id, building_id)

        return faults_per_month
    
    except HTTPException as http_exception:
        raise http_exception
    
    except ValueError as ve:
         raise HTTPException(status_code=500, detail=str(ve))


@analytics_router.get("/leak_probability")
def get_leak_probability(client_id: str, building_id: str):
    try:
        if not ObjectId.is_valid(client_id) or not ObjectId.is_valid(building_id):
            raise HTTPException(status_code=400, detail="Invalid client ID or building ID format. Please provide valid ObjectIds.")
        
        leak_probability = calculate_leak_probability(client_id, building_id)
        return leak_probability
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An internal error occurred: {str(e)}")


@analytics_router.get("/device_health")
def get_device_health(client_id: str, building_id: str):
    try:
        if not ObjectId.is_valid(client_id) or not ObjectId.is_valid(building_id):
            raise HTTPException(status_code=400, detail="Invalid client ID or building ID format. Please provide valid ObjectIds.")
        
        # print(client_id)
        # print(building_id)
        
        device_health = calculate_device_health(client_id, building_id)
        return device_health
    
    except HTTPException as http_exception:
        raise http_exception
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"An internal error occurred: {str(e)}")
    
    
# @analytics_router.get("/calculate_coverage_percentage")
# def calculate_coverage(client_id: str, building_id: str):
#     try:
#         coverage_percentage = calculate_coverage_percentage(client_id, building_id)
#         return {"coverage_percentage": coverage_percentage}
#     except HTTPException as http_exception:
#         raise http_exception
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=f"An unexpected error occurred: {str(e)}")