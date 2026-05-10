import math

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
import os
import zipfile
from pathlib import Path
from pandas import read_csv
from ..db.models import *
import asyncio
from datetime import date

FILENAME_TO_MODEL = {
    "agency": Agency,
    "calendar": Calendar,
    "calendar_dates": CalendarDate,
    "routes": Route,
    "shapes": Shape,
    "stop_times": StopTime,
    "stops": Stop,
    "trips": Trip,
}

async def upload_zip_to_db(zip_file_path: str, db_url: str):
    print("Unzipping zip")
    # unzip files to temporary directory
    with zipfile.ZipFile(zip_file_path, 'r') as zip_ref:
        os.makedirs("temp_unzip", exist_ok=True)
        zip_ref.extractall("temp_unzip")

    print("Uploading to database")
    # create async engine and session
    engine = create_async_engine(db_url, echo=True)
    async_session = async_sessionmaker(engine, expire_on_commit=False)

    async with async_session() as session:
        for file in Path("temp_unzip").glob("*.txt"):
            print(f"Processing file: {file.name}")
            with open(file, 'r') as f:
                reader = read_csv(f).to_dict(orient='records')
                for row in reader:
                    for key in row:
                        if isinstance(row[key], float) and math.isnan(row[key]):
                            row[key] = None
                        if ("_date" in key or key == "date") and len(str(row[key])) == 8:
                            row[key] = date(int(str(row[key])[:4]), int(str(row[key])[4:6]), int(str(row[key])[6:]))
                        if "_id" in key:
                            row[key] = str(row[key])

                    session.add(FILENAME_TO_MODEL[file.stem](**row))
        await session.commit()

    # remove temporary directory
    for file in Path("temp_unzip").glob("*"):
        file.unlink()
    os.rmdir("temp_unzip")
                    
if __name__ == "__main__":
    asyncio.run(upload_zip_to_db("backend/scripts/google_transit(1).zip", os.getenv("DB_URL")))