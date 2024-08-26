from flask import Flask
from flask import Blueprint
from flask import current_app
from renderer import Reader, Lexer, Parser
import os

app = Blueprint('app', __name__)

TABDOWN_FILE_EXT = '.td'
datadir = None
def sanitize(filename):
    return filename.replace('.', '').lstrip('/')

@app.route("/")
def dir():
    found = []
    mypath = current_app.config['datadir']
    files = [f for f in os.listdir(mypath) if f.endswith(TABDOWN_FILE_EXT) and os.path.isfile(os.path.join(mypath, f))]
    for file in files:
        metaCount = 0
        data = {
            'path': file.rstrip(TABDOWN_FILE_EXT)
        }
        with open(os.path.join(mypath, file)) as content:
            l = "\n"
            while metaCount < 2:
                l = content.readline()
                if l.startswith('---'):
                    metaCount = metaCount + 1
                if metaCount == 1 and ':' in l:
                    parts = l.split(':')
                    data[parts[0].lstrip('%').strip()] = parts[1].strip()
        found.append(data)

    return found

@app.route("/<name>")
def getfile(name):
    mypath = current_app.config['datadir']
    name = sanitize(name) + TABDOWN_FILE_EXT
    fullpath = os.path.join(mypath, name)
    if not os.path.exists(fullpath):
        return "no such file", 404
    with open(fullpath) as tdfile:
        reader = Reader(tdfile)
        lexie = Lexer(reader)
        parser = Parser(lexie)
        return parser.parseDocument()

def create_app(datadir):
    myapp = Flask(__name__)
    myapp.config['datadir'] = datadir
    myapp.register_blueprint(app)

    return myapp


if __name__ == '__main__':
    from optparse import OptionParser
    parser = OptionParser()
    parser.add_option('-d', '--data-directory', dest='ddir', type='string',
                      help="Path of tabdown file directory")
    parser.add_option('-H', '--host', dest='host', type='string', default="0.0.0.0",
                      help="Host at which to serve files")
    parser.add_option('-p', '--port', dest='port', type='string', default="8959",
                      help="Port at which to serve files")
    (opts, args) = parser.parse_args()
    myapp = create_app(opts.ddir)
    myapp.run(opts.host, opts.port)
