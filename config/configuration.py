import os

# Comment these two line before going in production
# from dotenv import load_dotenv
# load_dotenv()

MONGODB_URI = os.environ.get("MONGODB_URI")
SECRET_KEY = os.environ.get("SECRET_KEY")
PORT = int(os.environ.get("PORT"))