import argparse, sys
from pathlib import Path
deps=Path(__file__).parent/'.deps'
if deps.exists(): sys.path.insert(0,str(deps))
from app.server import serve
if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Muhawwil local file converter')
    parser.add_argument('--port',type=int,default=8765)
    serve(parser.parse_args().port)
