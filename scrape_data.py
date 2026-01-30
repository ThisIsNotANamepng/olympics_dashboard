# Runs with a cron job every hour, gets medal data and saves to the database

import requests
from bs4 import BeautifulSoup
import time
import sqlite3
import pandas as pd

DATABASE = "database.db"

url = 'https://en.wikipedia.org/wiki/2026_Winter_Olympics_medal_table'
table_class = 'wikitable'


def get_data_from_db():
    """
    Connects to SQLite database and retrieves country data with medal counts.
    Joins 'countries' and 'medals' tables to ensure accurate 'medals' aggregation.
    """
    conn = sqlite3.connect(DATABASE)

    # SQL Query to join tables and get total medals
    # Uses LEFT JOIN to include countries even if they have 0 medals
    query = '''
        SELECT 
            c.country,
            c.population,
            c.athletes,
            c.gdp,
            c.total as medals
        FROM countries c
       
    '''

    df = pd.read_sql(query, conn)
    conn.close()
    return df

def set_rankings(timestamp):
    def calculate_rankings(dataframe, weights):
        """
        Calculates a composite score based on weighted, normalized metrics.
        """
        df = dataframe.copy()

        # 1. Handle division by zero (replace 0 with NaN temporarily, handle later)
        # Population, Athletes, and GDP should not be 0 for calculation purposes
        cols_to_check = ['population', 'athletes', 'gdp']
        for col in cols_to_check:
            df[col] = df[col].replace(0, pd.NA)

        # 2. Calculate the raw metrics
        # Medals per 1,000,000 people (Population is often integer, can be large)
        df['medals_per_capita'] = df['medals'] / (df['population'] / 100000)

        # Medals per athlete
        df['medals_per_athlete'] = df['medals'] / df['athletes']

        # Medals per GDP
        df['medals_per_gdp'] = df['medals'] / (df['gdp'] / 10000000000)

        # Fill NaNs (resulting from division by zero) with 0 for ranking purposes
        # (Countries with 0 pop/athletes/gdp essentially get 0 score for that metric)
        df = df.fillna(0)

        # 3. Normalize the metrics (Min-Max Scaling)
        # Scales values between 0 and 1
        def min_max_scaling(series):
            # Avoid division by zero if all values are the same or empty
            if series.max() == series.min():
                return pd.Series([0.5] * len(series), index=series.index)
            return (series - series.min()) / (series.max() - series.min())

        df['norm_capita'] = min_max_scaling(df['medals_per_capita'])
        df['norm_athlete'] = min_max_scaling(df['medals_per_athlete'])
        df['norm_gdp'] = min_max_scaling(df['medals_per_gdp'])

        # 4. Calculate the weighted score
        df['weighted_score'] = (
            df['norm_capita'] * weights.get('capita', 1) +
            df['norm_athlete'] * weights.get('athlete', 1) +
            df['norm_gdp'] * weights.get('gdp', 1)
        )

        # 5. Rank the countries (Score based)
        df['rank'] = df['weighted_score'].rank(ascending=False)

        # Sort by rank
        df = df.sort_values('rank')

        return df

    # --- MAIN EXECUTION ---


    # 2. Load Data
    try:
        raw_data = get_data_from_db()
    except Exception as e:
        print(f"Error connecting to database: {e}")
        exit()

    # 3. Define Weights
    # Adjust these values to prioritize different factors
    user_weights = {
        'capita': 0.3,
        'athlete': 0.5,
        'gdp': 0.2
    }

    # 4. Calculate Rankings
    final_rankings = calculate_rankings(raw_data, user_weights)

    # 5. Display Top 20 Results
    #cols_to_display = ['country', 'rank', 'weighted_score', 'medals', 'athletes', 'population', 'medals_per_capita', 'medals_per_athlete', 'medals_per_gdp']

    # Optional: Format float columns for better readability
    #pd.set_option('display.float_format', '{:.4f}'.format)

    #print("\n--- Top 20 Ranked Countries ---")
    #print(final_rankings.head(20)[cols_to_display])

    with sqlite3.connect(DATABASE) as conn:
        cur = conn.cursor()

        timestamp = str(timestamp)
        for country, rank in zip(final_rankings["country"], final_rankings["rank"]):
            cur.execute("update countries set rank = ? where country = ?;", (rank, country,))
            cur.execute("update medals set rank = ? where country = ? and time = ?;", (rank, country, timestamp,))


# Send a GET request to the Wikipedia URL
headers = {"User-Agent": "FamilyOlympicsMedalGrabber/1.0 (hagenjj4111@uwec.edu)"}
response = requests.get(url, headers=headers)

# Check if the request was successful
if response.status_code == 200:
    # Parse the HTML content using BeautifulSoup
    soup = BeautifulSoup(response.content, 'html.parser')
    
    # Find the table with the specified class
    table = soup.find('table', class_=table_class)
    
    if table:
        # Extract data from the table
        data = []
        rows = table.find_all('tr')
        for row in rows:
            row_data = []
            cells = row.find_all(['th', 'td'])
            for cell in cells:
                row_data.append(cell.get_text(strip=True))
            if row_data:
                data.append(row_data)
                
    else:
        print("Table not found.")
else:
    print("Failed to retrieve the webpage.")


#  ------ Inserts medals
if data:
    with sqlite3.connect(DATABASE) as conn:
        cur = conn.cursor()
        current_time = time.time()

        to_format = cur.execute("SELECT country FROM countries;").fetchall()
        taken_countries = []

        for i in to_format:
            taken_countries.append(i[0])        

        for row in data:
            
            if len(row)>5:
                del row[0]
            
            #print(row)

            # If the country is taken by a family member
            if row[0] in taken_countries:
                print(row)
                cur.execute("INSERT INTO medals(time,country,gold,silver,bronze) VALUES(?,?,?,?,?)", (str(current_time), row[0], row[1], row[2], row[3],))
                cur.execute("UPDATE countries SET gold = ?, silver = ?, bronze = ?, total = ? WHERE country = ?", (row[1], row[2], row[3], int(row[1])+int(row[2])+int(row[3]), row[0],))

    set_rankings(current_time)