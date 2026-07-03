# Community KB Article Counter

This application is a data visualization dashboard that tracks and visualizes the number of knowledge base articles posted per author, per month, on a community platform. It is designed specifically for communities powered by [Bevy](https://bevy.com/). It fetches data dynamically via the community's `sitemap.xml` file.

## Features
- Extracts article metadata directly from the community sitemap.
- Deduplicates articles across sitemap entries for accurate counts.
- Visualizes article counts using an interactive stacked bar chart.
- Includes data filtering by month and by author.
- Leaderboard table showing authors ranked by total articles in the selected period.
- CSV export for the leaderboard data.
- Lightweight Python architecture built with Streamlit and Plotly.

## Local Development Setup

1. Clone the repository.
2. Create and activate a virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Run the application:
   ```bash
   streamlit run app.py
   ```
5. Open your browser to `http://localhost:8501`.

## Docker Usage

You can run this application using Docker.

### Build the Image
```bash
docker build -t bevy-counter .
```

### Run the Container
```bash
docker run -d --restart always -p 8501:8501 bevy-counter
```
Access the application at `http://localhost:8501`.

## Using the Application
1. In the sidebar, enter the target **Community URL** (e.g., `https://community.example.com/`).
2. Adjust the slider to define how many recent months of historical data to fetch.
3. Click the **Fetch Data** button.
4. Use the dropdown menus to filter the resulting dataset.
