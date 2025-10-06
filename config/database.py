import sys
from pymongo import MongoClient
from config.configuration import MONGODB_URI
from config.logger import logger

MONGO_DB_NAME = "Facade_DB"
mongo_client = None

def get_mongo_client():
    global mongo_client
    if mongo_client is None:
        logger.info("Connecting to MongoDB")
        try:
            mongo_client = MongoClient(MONGODB_URI)
            mongo_client.list_database_names()
            logger.info("Connected to MongoDB!")
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB : {e}")
            sys.exit(1)
        
    return mongo_client


def get_mongo_db():
    client = get_mongo_client()
    db = client[MONGO_DB_NAME]
    return db

def close_mongo_client():
    global mongo_client
    if mongo_client:
        mongo_client.close()
        mongo_client = None

def cleanup():
    close_mongo_client()