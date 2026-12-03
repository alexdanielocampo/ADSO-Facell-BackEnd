from flask import Flask
from src.models import Base, engine

app = Flask(__name__)

Base.metadata.create__all(engine)

@app.route('/')
def hello_word():
    return 'Hello, Word!'

if __name__ == '__main__':
    app.run(debug=True)