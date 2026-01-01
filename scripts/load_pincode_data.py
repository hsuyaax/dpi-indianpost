"""
DHRUVA Address Validation System - Load Pincode Data

Script to load India Post pincode database.
Data source: data.gov.in
"""

import csv
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_pincode_data(csv_file: str, db_url: str = None):
    """
    Load pincode data from CSV into PostgreSQL.
    
    Expected CSV format:
    officename,pincode,officetype,deliverystatus,divisionname,regionname,
    circlename,taluk,districtname,statename
    
    Args:
        csv_file: Path to CSV file with pincode data
        db_url: Database URL (uses env var if not provided)
    """
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db_models import Pincode, Base
    from app.config import get_settings
    
    # Get database URL
    if db_url is None:
        settings = get_settings()
        db_url = settings.database_url
    
    # Create engine and session
    engine = create_engine(db_url)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    # Read and load CSV
    count = 0
    batch_size = 1000
    batch = []
    
    print(f"Loading pincode data from {csv_file}...")
    
    try:
        with open(csv_file, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                pincode = Pincode(
                    pincode=row.get('pincode', '').strip(),
                    office_name=row.get('officename', '').strip(),
                    office_type=row.get('officetype', '').strip(),
                    delivery_status=row.get('deliverystatus', '').strip(),
                    division_name=row.get('divisionname', '').strip(),
                    region_name=row.get('regionname', '').strip(),
                    circle_name=row.get('circlename', '').strip(),
                    taluk=row.get('taluk', '').strip(),
                    district=row.get('districtname', '').strip(),
                    state=row.get('statename', '').strip()
                )
                
                batch.append(pincode)
                count += 1
                
                if len(batch) >= batch_size:
                    session.bulk_save_objects(batch)
                    session.commit()
                    batch = []
                    print(f"  Loaded {count} records...")
            
            # Save remaining batch
            if batch:
                session.bulk_save_objects(batch)
                session.commit()
        
        print(f"Successfully loaded {count} pincode records.")
        
    except FileNotFoundError:
        print(f"Error: File not found - {csv_file}")
        print()
        print("Download pincode data from:")
        print("https://data.gov.in/resource/all-india-pincode-directory")
        return False
    except Exception as e:
        session.rollback()
        print(f"Error loading data: {e}")
        return False
    finally:
        session.close()
    
    return True


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Load India Post pincode data')
    parser.add_argument('csv_file', help='Path to pincode CSV file')
    parser.add_argument('--db-url', help='Database URL (optional)')
    
    args = parser.parse_args()
    
    success = load_pincode_data(args.csv_file, args.db_url)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
