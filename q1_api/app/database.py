import os
from pymongo import MongoClient

mongo_client = MongoClient(
    os.getenv(
        "MONGODB_URI",
        "mongodb://127.0.0.1:27017/?replicaSet=rs0&directConnection=true",
    ),
    serverSelectionTimeoutMS=3000,
)

database = mongo_client[
    os.getenv("MONGODB_DATABASE", "securities_verification")
]
batches_collection = database["batches"]
cases_collection = database["cases"]
exports_collection = database["exports"]
