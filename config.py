# Flask Configuration Settings

import os

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'your_default_secret_key'
    DEBUG = False
    TESTING = False
    DATABASE_URI = os.environ.get('DATABASE_URI') or 'sqlite:///app.db'

class DevelopmentConfig(Config):
    DEBUG = True
    DATABASE_URI = os.environ.get('DATABASE_URI') or 'sqlite:///dev.db'

class TestingConfig(Config):
    TESTING = True
    DATABASE_URI = os.environ.get('DATABASE_URI') or 'sqlite:///test.db'

class ProductionConfig(Config):
    DATABASE_URI = os.environ.get('DATABASE_URI') or 'sqlite:///prod.db'