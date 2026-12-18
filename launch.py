"""Start a local JobPilot session and open its workspace in the browser."""
import argparse
import webbrowser
from http.server import ThreadingHTTPServer
from serve import Handler

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8771,help="Local port (default: 8771)")
    parser.add_argument("--no-browser",action="store_true")
    options=parser.parse_args()
    if not 1<=options.port<=65535:
        parser.error("port must be between 1 and 65535")
    with ThreadingHTTPServer(("127.0.0.1",options.port),Handler) as server:
        url=f"http://127.0.0.1:{options.port}/"
        print(f"JobPilot is available at {url} (Ctrl+C to stop).",flush=True)
        if not options.no_browser:
            webbrowser.open(url,new=2)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__=="__main__":
    main()
