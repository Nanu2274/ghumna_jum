import uvicorn

if __name__ == "__main__":
    # reload=True restarts the server when source files change. Use only in development.
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
