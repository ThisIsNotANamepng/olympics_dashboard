from flask import Flask, render_template, request, send_file, jsonify, redirect, session
from pathlib import Path
import time
import csv 
from datetime import datetime
import sqlite3
import olympics
import random
from collections import defaultdict
import math
from datetime import datetime

app = Flask(__name__)

app.secret_key = b'm#HS3Z65D&TFIyg(&^**d76^*fd66d!TjT6Kzr'

DATABASE = 'database.db'


def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def create_database():
    conn = get_db_connection()
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS medals (
            time TEXT NOT NULL,
            country TEXT NOT NULL,
            gold INTEGER DEFAULT 0,
            silver INTEGER DEFAULT 0,
            bronze INTEGER DEFAULT 0,
            rank INTEGER DEFAULT 0
        )''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS countries (
            country TEXT UNIQUE NOT NULL,
            population INTEGER,
            athletes INTEGER,
            person TEXT,
            gdp INTEGER,
            gold INTEGER,
            silver INTEGER,
            bronze INTEGER,
            total INTEGER,
            rank INTEGER,
            image_path TEXT
        )''')

    conn.commit()
    conn.close()


def get_graph_data():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    query = '''
        SELECT m.time, m.country, m.gold, m.silver, m.bronze, c.athletes
        FROM medals m
        JOIN countries c ON m.country = c.country
        ORDER BY m.time ASC
    '''
    c.execute(query)
    rows = c.fetchall()
    conn.close()


    # Group data by time
    time_data = defaultdict(list)
    all_countries = set()

    for r in rows:
        time, country, gold, silver, bronze, athletes = r
        time = datetime.fromtimestamp(float(time))
        time = time.strftime("%m-%d %H:%M")

        total = gold + silver + bronze
        all_countries.add(country)

        # Calculate MPA now
        mpa = (total / athletes) if athletes and athletes > 0 else 0

        time_data[time].append({
            'country': country,
            'total': total,
            'mpa': round(mpa, 2)
        })

    labels = sorted(time_data.keys())

    # Assign a distinct color to each country so they match across graphs
    def get_color(country):
        random.seed(country) # Seed with country name for consistency
        return f'rgb({random.randint(0, 255)}, {random.randint(0, 255)}, {random.randint(0, 255)})'

    country_colors = {c: get_color(c) for c in all_countries}

    # Initialize containers for the 3 graphs
    graph_data = {
        'total_medals': {
            'labels': labels,
            'datasets': []
        },
        'rank': {
            'labels': labels,
            'datasets': []
        }
    }

    # Process data for each time point
    for t in labels:
        snapshot = time_data[t]

        # Calculate Rank: Sort by Total Medals descending
        # Rank 1 is highest total
        sorted_snapshot = sorted(snapshot, key=lambda x: x['total'], reverse=True)

        # Map country -> rank for this timestamp
        ranks = {item['country']: i + 1 for i, item in enumerate(sorted_snapshot)}

        # Build datasets
        for country in all_countries:
            # We need to append data in order of 'labels'
            # Since we are inside the time loop, we are actually iterating time.
            # It is easier to build the lists by iterating countries INSIDE the time loop, 
            # but to initialize the list structure, let's restructure slightly.
            pass

    # Restructuring loop for clarity:
    # 1. Map data by metric
    metrics_by_country = {c: {'total': [], 'mpa': [], 'rank': []} for c in all_countries}

    for t in labels:
        snapshot = time_data[t]
        ranks = {item['country']: i + 1 for i, item in enumerate(sorted(snapshot, key=lambda x: x['total'], reverse=True))}

        # Create a dict for easy lookup of this timestamp's stats
        current_stats = {item['country']: item for item in snapshot}

        for country in all_countries:
            if country in current_stats:
                metrics_by_country[country]['total'].append(current_stats[country]['total'])
                metrics_by_country[country]['mpa'].append(current_stats[country]['mpa'])
                metrics_by_country[country]['rank'].append(ranks[country])
            else:
                # Handle missing data points (e.g., country didn't exist yet)
                metrics_by_country[country]['total'].append(None)
                metrics_by_country[country]['mpa'].append(None)
                metrics_by_country[country]['rank'].append(None)

    # Populate final dictionary
    for country in all_countries:
        color = country_colors[country]

        graph_data['total_medals']['datasets'].append({
            'label': country,
            'data': metrics_by_country[country]['total'],
            'borderColor': color,
            'backgroundColor': color,
            'tension': 0.1
        })

        graph_data['rank']['datasets'].append({
            'label': country,
            'data': metrics_by_country[country]['rank'],
            'borderColor': color,
            'backgroundColor': color,
            'tension': 0.1
        })

    return graph_data

# example usage: data = get_graph_data('my.db')



create_database()

@app.route('/')
def index():


    with sqlite3.connect(DATABASE) as conn:
        cur = conn.cursor()

        countries = cur.execute("select country from countries order by rank;").fetchall()
        names = cur.execute("select person from countries order by rank;").fetchall()
        gold_medals = cur.execute("select gold from countries order by rank;").fetchall()
        silver_medals = cur.execute("select silver from countries order by rank;").fetchall()
        bronze_medals = cur.execute("select bronze from countries order by rank;").fetchall()
        total_medals = cur.execute("select total from countries order by rank;").fetchall()
        ranks = cur.execute("select rank from countries order by rank;").fetchall()
        gdps = cur.execute("select gdp from countries order by rank;").fetchall()
        populations = cur.execute("select population from countries order by rank;").fetchall()
        athletess = cur.execute("select athletes from countries order by rank;").fetchall()
        image_paths = cur.execute("select image_path from countries order by rank;").fetchall()

        for i in range(len(gold_medals)):
            gold_medals[i] = gold_medals[i][0]
            silver_medals[i] = silver_medals[i][0]
            bronze_medals[i] = bronze_medals[i][0]
            total_medals[i] = total_medals[i][0]
            ranks[i] = ranks[i][0]
            gdps[i] = gdps[i][0]
            populations[i] = populations[i][0]
            athletess[i] = athletess[i][0]
            image_paths[i] = image_paths[i][0]


    #  In order of ranking, add details to dictionary for leaderboard
    leaderboard = []
    medals_per_athlete = []
    medals_per_capita = []
    medals_per_gdp = []

    for i in range(len(countries)):
        leaderboard.append({
            "country": countries[i],
            "name": names[i],
            "gold": gold_medals[i],
            "silver": silver_medals[i],
            "bronze": bronze_medals[i],
            "total": total_medals[i],
            "medals_per_capita": total_medals[i] / populations[i] * 100000,
            "medals_per_athlete": round(total_medals[i] / athletess[i], 5),
            "medals_per_gdp": total_medals[i] / gdps[i] * 10000000000,
            "image_path": image_paths[i],
            "rank": ranks[i]
        })

        medals_per_athlete.append(total_medals[i] / athletess[i])
        medals_per_capita.append(total_medals[i] / populations[i])
        medals_per_gdp.append(total_medals[i] / gdps[i])


    """
    gold_medals
    silver_medals
    bronze_medals
    total_medals

    medals_per_capita
    medals_per_athlete
    medals_per_gdp

    rank_timeline
    total_medals_timeline
    """

    chart_data = get_graph_data()


    return render_template('olympics.html', gold_medals = gold_medals, silver_medals = silver_medals, bronze_medals = bronze_medals, medals = total_medals, countries = countries, medals_per_capita = medals_per_capita, medals_per_athlete = medals_per_athlete, medals_per_gdp = medals_per_gdp, leaderboard = leaderboard, chart_data=chart_data)


if __name__ == '__main__':
    app.run(host="0.0.0.0", debug=True)
    #app.run(host="127.0.0.1", debug=True)
