from pymongo import MongoClient

cli = MongoClient('localhost', 27017)
db = cli.get_database('ai-bulletin-sample')
articles = db.get_collection('articles')

articles.delete_many({})
