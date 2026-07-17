"""
Convenience launcher for AI SubHunter CMS.
Run: python cms/start.py  or  python -m cms.start
"""
import uvicorn
from cms.main import app
from cms.config import HOST, PORT

if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT, reload=False)
