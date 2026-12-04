# Smart Vehicle Manufacturing Management System

Python (Flask) + SQLite web application.

## Run
1. Install Python 3.
2. Open a terminal in this folder.
3. pip install -r requirements.txt
4. python app.py
5. Open http://127.0.0.1:5000

The database (factory.db) with sample data is created on first run.

## Modules
Dashboard, Inventory, Employees, Production, Quality

## Workflow
Planned > Assembly > Painting > Quality Check > Completed
A failed inspection returns the order to Assembly.
