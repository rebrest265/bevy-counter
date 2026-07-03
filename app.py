import streamlit as st
import pandas as pd
import plotly.express as px
import requests
import os
from bs4 import BeautifulSoup
import concurrent.futures
import xml.etree.ElementTree as ET
from urllib.parse import urlparse, urljoin

# Set page config
st.set_page_config(page_title="Community KB Article Counter", layout="wide", page_icon="📊")
app_version = os.environ.get("APP_VERSION", "Dev")
st.sidebar.markdown(f"Version: **{app_version}**")
st.title("Community KB Article Counter")
st.markdown("Visualize the number of posted articles in the community per author per month.")

# Hide Streamlit Deploy Button and Main Menu
st.markdown("""
    <style>
        .stAppDeployButton {display:none;}
        #MainMenu {visibility: hidden;}
    </style>
""", unsafe_allow_html=True)

# Sidebar
st.sidebar.header("Data Source Settings")
community_url = st.sidebar.text_input("Community URL", value="")
num_months = st.sidebar.slider("Number of recent months to fetch", min_value=1, max_value=24, value=3)

base_url = community_url.rstrip("/")

@st.cache_data(ttl=3600)
def fetch_article_metadata(url):
    """Scrape the author and date from the article page meta tags."""
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')

            author = "Unknown Author"
            published_at = None
            title = soup.title.string if soup.title else url
            if title:
                title = title.split(" |")[0].strip()

            # Author: Look for article:author meta tag (standard in Bevy communities)
            article_author = soup.find('meta', attrs={'property': 'article:author'})
            if article_author and article_author.get('content'):
                author = article_author['content']
            else:
                # Fallback
                meta_author = soup.find('meta', attrs={'name': 'author'})
                if meta_author and meta_author.get('content') and "Community" not in meta_author.get('content'):
                    author = meta_author['content']

            # Date: Look for article:published_time
            article_date = soup.find('meta', attrs={'property': 'article:published_time'})
            if article_date and article_date.get('content'):
                published_at = article_date['content']
            else:
                # Fallback: dc:date or name=article:published_time
                dc_date = soup.find('meta', attrs={'name': 'dc:date'})
                if dc_date and dc_date.get('content'):
                    published_at = dc_date['content']

            return {
                "title": title,
                "link": url,
                "author": author,
                "published_at": published_at
            }
    except Exception:
        pass

    return {
        "title": url,
        "link": url,
        "author": "Unknown Author",
        "published_at": None
    }


def normalize_url(url):
    """Strip query parameters and fragments to deduplicate sitemap URLs."""
    parsed = urlparse(url)
    # Reconstruct without query and fragment, ensure trailing slash
    clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
    if not clean.endswith("/"):
        clean += "/"
    return clean


def fetch_community_data(base_url, months_to_fetch):
    sitemap_url = f"{base_url}/sitemap.xml"
    response = requests.get(sitemap_url, timeout=10)
    if response.status_code != 200:
        raise ValueError(f"Failed to fetch sitemap: HTTP {response.status_code}. Make sure this is a valid Bevy community URL.")

    try:
        root = ET.fromstring(response.content)
    except Exception:
        raise ValueError("Failed to parse sitemap XML.")

    namespaces = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}

    # Get all post sitemaps
    post_sitemaps = []
    for sitemap in root.findall('ns:sitemap', namespaces):
        loc = sitemap.find('ns:loc', namespaces).text
        if 'sitemap-posts-' in loc:
            post_sitemaps.append(loc)

    # Sort descending (most recent months first)
    post_sitemaps = sorted(post_sitemaps, reverse=True)

    # Take only the requested number of recent months
    sitemaps_to_fetch = post_sitemaps[:months_to_fetch]

    if not sitemaps_to_fetch:
        raise ValueError("No post sitemaps found in the sitemap index.")

    # Collect all unique article URLs from the selected monthly sitemaps
    seen_urls = set()
    article_urls = []

    for sm_url in sitemaps_to_fetch:
        sm_resp = requests.get(sm_url, timeout=10)
        if sm_resp.status_code == 200:
            sm_root = ET.fromstring(sm_resp.content)
            for url_tag in sm_root.findall('ns:url', namespaces):
                loc = url_tag.find('ns:loc', namespaces).text
                clean_url = normalize_url(loc)

                # Skip forum index pages (no /topic/ segment)
                if '/topic/' not in clean_url:
                    continue

                # Deduplicate
                if clean_url not in seen_urls:
                    seen_urls.add(clean_url)
                    article_urls.append(clean_url)

    if not article_urls:
        raise ValueError("No article URLs found in the selected sitemaps.")

    data = []
    total = len(article_urls)
    progress_text = f"Extracting metadata from {total} articles across {len(sitemaps_to_fetch)} months..."
    my_bar = st.progress(0, text=progress_text)

    # Use ThreadPoolExecutor to fetch article pages concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
        future_to_url = {executor.submit(fetch_article_metadata, url): url for url in article_urls}

        for i, future in enumerate(concurrent.futures.as_completed(future_to_url)):
            meta = future.result()

            # Parse Date
            try:
                if meta['published_at']:
                    dt = pd.to_datetime(meta['published_at'])
                    month_key = dt.strftime('%Y-%m')
                else:
                    month_key = 'Unknown'
                    dt = None
            except Exception:
                month_key = 'Unknown'
                dt = None

            meta['published_at'] = dt
            meta['monthKey'] = month_key
            data.append(meta)

            my_bar.progress((i + 1) / total, text=progress_text)

    my_bar.empty()
    return pd.DataFrame(data)

# Initialize session state for data so filters don't reset the fetch
if 'data' not in st.session_state:
    st.session_state.data = None

# Fetch trigger
if st.sidebar.button("Fetch Data", type="primary"):
    if not community_url:
        st.sidebar.error("Please provide a Community URL.")
    else:
        with st.spinner("Fetching sitemap and extracting metadata..."):
            try:
                df = fetch_community_data(base_url, num_months)
                st.session_state.data = df
            except Exception as e:
                st.error(f"Error fetching data: {e}")

# Render UI if data exists
if st.session_state.data is not None:
    df = st.session_state.data

    if df.empty:
        st.warning("No articles found.")
    else:
        st.success(f"Successfully loaded {len(df)} articles.")

        # Filters
        col1, col2 = st.columns(2)

        months = ["All"] + sorted([m for m in df['monthKey'].unique() if m != 'Unknown'], reverse=True)
        authors = ["All"] + sorted(df['author'].unique().tolist())

        selected_month = col1.selectbox("Filter by Month", months)
        selected_author = col2.selectbox("Filter by Author", authors)

        # Apply Filters
        filtered_df = df.copy()
        if selected_month != "All":
            filtered_df = filtered_df[filtered_df['monthKey'] == selected_month]
        if selected_author != "All":
            filtered_df = filtered_df[filtered_df['author'] == selected_author]

        st.write(f"Showing **{len(filtered_df)}** articles:")

        # Chart
        if not filtered_df.empty:
            agg_df = filtered_df.groupby(['monthKey', 'author']).size().reset_index(name='count')

            fig = px.bar(
                agg_df,
                x='monthKey',
                y='count',
                color='author',
                title="Articles per Author per Month",
                labels={'monthKey': 'Month', 'count': 'Number of Articles', 'author': 'Author'},
                barmode='stack',
                color_discrete_sequence=px.colors.qualitative.Pastel
            )

            fig.update_layout(
                plot_bgcolor='rgba(0,0,0,0)',
                paper_bgcolor='rgba(0,0,0,0)',
                xaxis=dict(showgrid=False),
                yaxis=dict(showgrid=True, gridcolor='rgba(255,255,255,0.1)')
            )

            st.plotly_chart(fig, use_container_width=True)

        # Leaderboard
        st.subheader("Leaderboard")
        if not filtered_df.empty:
            leaderboard_df = (
                filtered_df.groupby('author')
                .size()
                .reset_index(name='Total Articles')
                .sort_values('Total Articles', ascending=False)
                .reset_index(drop=True)
            )
            leaderboard_df.index = leaderboard_df.index + 1
            leaderboard_df.index.name = "Rank"
            leaderboard_df = leaderboard_df.rename(columns={'author': 'Author'})

            st.dataframe(leaderboard_df, use_container_width=True)

            # CSV export
            csv = leaderboard_df.to_csv(index=True)
            st.download_button(
                label="Export Leaderboard as CSV",
                data=csv,
                file_name="leaderboard.csv",
                mime="text/csv",
            )
        else:
            st.info("No data to display for the selected filters.")

        # Articles Table
        st.subheader("Articles")
        st.dataframe(
            filtered_df[['title', 'author', 'monthKey', 'link']],
            use_container_width=True,
            column_config={
                "link": st.column_config.LinkColumn("Article Link")
            }
        )
else:
    st.info("Click 'Fetch Data' in the sidebar to load and visualize the articles.")
