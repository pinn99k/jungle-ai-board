from pymongo import MongoClient

client = MongoClient('localhost', 27017, tz_aware=True)
db = client.get_database('ai-bulletin-sample')
