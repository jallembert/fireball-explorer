"""
CS 230 Final Project: Fireball Explorer

Name:      Jordy Allembert
Section:   2
Dataset:   NASA Fireballs, 1988-2026 (nasa_fireballs.csv), from the CS 230 dataset list
App URL:   https://fireball-explorer-oh4mztlucu5r7cy4f49zxc.streamlit.app/
LLM used:  Claude (Anthropic)
References: CS 230 lectures 14 (Streamlit), 15-17 (pandas, visualization, data prep);
            pydeck documentation (https://deckgl.readthedocs.io/)

Description:
An app for a student who is into space and wants to explore where meteors have
exploded over Earth (fireballs), how often they are detected, and which ones
were the most powerful. It answers three questions:
  1. Where did fireballs explode in a chosen range of years?   (map)
  2. How many fireballs were detected each year in a hemisphere? (bar chart)
  3. What were the N most powerful fireballs?                    (table + bar chart)
"""

import os
import pandas as pd
import pydeck as pdk
import matplotlib.pyplot as plt
import streamlit as st

DATA_FILE = "nasa_fireballs.csv"   # relative path so the app runs on any computer
FAVORITES_FILE = "favorites.csv"  # where saved favorite fireballs are kept
BIGGEST_DOT = 150                  # energy above this gets the same (largest) dot size

#[DEPLOY] IDENTIFY & EXPLAIN – DATA_FILE, requirements.txt: getting the app to run on Streamlit Cloud
# I put app.py, nasa_fireballs.csv, and requirements.txt in one GitHub repo,
# and Streamlit Community Cloud runs the app from there. requirements.txt
# lists the packages it has to install (streamlit, pandas, pydeck, matplotlib).
# DATA_FILE is a relative path, so the app looks for the CSV in the project
# folder. For example, a path like C:/Users/... would only work on my own
# computer, but "nasa_fireballs.csv" works on the cloud too.
# One limit is that favorites.csv is saved on the cloud server, not in my
# GitHub repo, so saved favorites can reset when the app restarts.

# ---------------------------------------------------------------------------
# Loading and cleaning the data
# ---------------------------------------------------------------------------

def load_data(file_name):
    """Read the fireball CSV and return a cleaned DataFrame."""
    df = pd.read_csv(file_name)

    # Turn the date text into real dates, then pull out the year.
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    df["year"] = df["date"].dt.year

    # lat and lon are always positive in this file. The direction columns say
    # which side of the equator / prime meridian they are on, so South and
    # West values have to become negative before they go on a map.
    df.loc[df["lat-dir"] == "S", "lat"] = -df["lat"]
    df.loc[df["lon-dir"] == "W", "lon"] = -df["lon"]

    # A readable hemisphere column for the bar chart.
    df["hemisphere"] = "Northern"
    df.loc[df["lat-dir"] == "S", "hemisphere"] = "Southern"

    # A readable location label for the table and map tooltip, e.g. "41.8 S, 173.1 W"
    df["location"] = (df["lat"].abs().astype(str) + " " + df["lat-dir"] + ", "
                      + df["lon"].abs().astype(str) + " " + df["lon-dir"])

    df = df.drop_duplicates()
    return df


def dot_size(energy):
    """Map dot radius in meters. Bigger energy = bigger dot, but capped so one
    huge fireball (Russia, 2013) doesn't cover the map."""
    if energy > BIGGEST_DOT:
        energy = BIGGEST_DOT
    return 40000 + energy * 2500


def dot_color(energy):
    """Map dot color by energy group. Uses the same cutoffs as the sidebar groups."""
    if energy < 10:
        return [50, 205, 50, 160]    # green = small
    elif energy < 100:
        return [255, 215, 0, 160]    # yellow = medium
    else:
        return [220, 20, 20, 160]    # red = large


# ---------------------------------------------------------------------------
# Chart helper
# ---------------------------------------------------------------------------

# Original AI version (kept for comparison):
# def make_bar_chart(data, title, xlabel, ylabel, color="tomato", horizontal=False):
#     """Draw a customized bar chart from a Series or DataFrame and return the figure."""
#     fig, ax = plt.subplots(figsize=(10, 4))
#     if horizontal:
#         data.plot(kind="barh", ax=ax, color=color)
#     else:
#         data.plot(kind="bar", ax=ax, color=color, rot=90)
#     ax.set_title(title)
#     ax.set_xlabel(xlabel)
#     ax.set_ylabel(ylabel)
#     ax.grid(axis="y" if not horizontal else "x", alpha=0.3)
#     fig.tight_layout()
#     return fig

#[AI_REWRITE] REVISE / REWRITE – make_bar_chart: rewrite of the AI-generated chart function
# I kept the original AI version in comments above and rewrote this version in
# smaller steps. I set grid_axis inside the if/else so the grid direction is
# clear for both chart styles. I also added comments explaining each step.
# For example, horizontal=True makes sideways bars and uses x-axis grid lines;
# horizontal=False makes upright bars and uses y-axis grid lines.
#
#[REUSE_FUNC] REVISE / REWRITE – make_bar_chart: one function reused for different charts
# This function has default values for horizontal and color, so I can call it
# in different ways without rewriting the chart setup. For example, the yearly
# page uses the default vertical chart, while the most-powerful page sets
# horizontal=True and color="firebrick".
def make_bar_chart(data, title, xlabel, ylabel, horizontal=False, color="tomato"):
    # Start with an empty chart. I made it wide (10 x 4) so a lot of years fit side by side
    fig, ax = plt.subplots(figsize=(10, 4))

    # Bars can go sideways or upright. I check once and set the grid direction here too
    if horizontal:
        # Sideways bars are easier to read when the labels are long
        data.plot(kind="barh", ax=ax, color=color)
        # Bar length is measured left to right, so the grid lines go along x
        grid_axis = "x"
    else:
        # Upright bars. With this many years, flat labels run into each other,
        # so rot=90 stands them up and each one stays readable
        data.plot(kind="bar", ax=ax, rot=90, color=color)
        # Bar height is measured up and down, so the grid lines go along y
        grid_axis = "y"

    # Label the chart so people know what they're looking at
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)

    # alpha=0.3 makes the grid lines semi transparent, so they help you read the values
    # without hiding the bars
    ax.grid(axis=grid_axis, alpha=0.3)

    # Without tight_layout the sideways year labels get cut off at the bottom
    fig.tight_layout()
    # Return the chart so the page can show it with st.pyplot(fig)
    return fig


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def home_page(df):
    st.title("☄️ Fireball Explorer")
    st.write(
        "A **fireball** is a meteor bright enough to light up the sky. NASA's "
        "sensors record when and where each one explodes in the atmosphere and "
        "how much energy it gives off. This app lets you explore "
        f"**{len(df)} fireballs** detected between **{df['year'].min()}** and "
        f"**{df['year'].max()}**."
    )
    st.write("Use the menu on the left to pick a question:")
    st.markdown(
        "1. **Map:** where did fireballs explode in a range of years?\n"
        "2. **Fireballs per year:** how many were detected each year in a hemisphere?\n"
        "3. **Most powerful:** what were the biggest ones?"
    )
    st.info(
        "**Units:** *Radiated energy* is the light given off, in units of 10¹⁰ joules. "
        "*Impact energy* is NASA's estimate of the total energy, in kilotons of TNT "
        "(the Hiroshima bomb was about 15 kilotons)."
    )


def map_page(df):
    st.header("1. Where did fireballs explode?")

    first_year = int(df["year"].min())
    last_year = int(df["year"].max())
    start, end = st.sidebar.slider("Year range", first_year, last_year, (2015, last_year))
    # Each energy group is (lowest, highest) radiated energy, in 10^10 J.
    #[DICT_DRIVEN] IDENTIFY & EXPLAIN – map_page: dictionary controls the energy-group choices
    # AI used this dictionary to connect each sidebar choice to its energy
    # range. The radio-button labels come from its keys, and the selected
    # range is used below to filter the fireballs. For example, choosing
    # "Medium (10 to 100)" sets low=10 and high=100.
    energy_groups = {
        "All": (0, 1000000),
        "Small (under 10)": (0, 10),
        "Medium (10 to 100)": (10, 100),
        "Large (100 and up)": (100, 1000000),
    }
    group = st.sidebar.radio("Energy group", list(energy_groups.keys()))
    low, high = energy_groups[group]

    # Keep fireballs that are in the year range AND in the chosen energy group.
    in_years = df["year"].between(start, end)
    in_group = (df["energy"] >= low) & (df["energy"] < high)
    shown = df[in_years & in_group].copy()

    if len(shown) == 0:
        st.warning("No fireballs match. Try picking more years or a different energy group.")
        return

    shown["radius"] = [dot_size(e) for e in shown["energy"]]
    #[LIST_COMP] AUGMENT – map_page: list comprehension applies my color function to every fireball
    # I wrote dot_color() to return a color for one energy value, then used this
    # list comprehension to make a color for every row in the filtered data.
    # For example, if an energy value is 50, dot_color(50) returns yellow, and
    # that color is added to the matching fireball's color column.
    shown["color"] = [dot_color(e) for e in shown["energy"]]
    shown["date_text"] = shown["date"].dt.strftime("%b %d, %Y")

    # Use the singular word when there is only one fireball.
    if len(shown) == 1:
        word = "fireball"
    else:
        word = "fireballs"

    st.write(f"Showing **{len(shown)} {word}** from {start} to {end} "
            f"in the **{group}** energy group. "
            "Bigger dots gave off more energy. Hover over a dot for details.")

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=shown,
        get_position=["lon", "lat"],
        get_radius="radius",
        get_fill_color="color",
        get_line_color=[120, 30, 10],
        stroked=True,
        line_width_min_pixels=1,
        pickable=True,
    )
    view = pdk.ViewState(latitude=10, longitude=0, zoom=0.6)
    tooltip = {"html": "<b>{date_text}</b><br/>{location}<br/>"
                       "Radiated energy: {energy} × 10¹⁰ J<br/>"
                       "Impact energy: {impact-e} kt"}
    st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view,
                             tooltip=tooltip, map_style=None))

    st.caption("Dot color shows the energy group: **green** = small (under 10), "
               "**yellow** = medium (10 to 100), **red** = large (100 and up), "
               "in units of 10¹⁰ J. Most fireballs explode over the ocean, because "
               "oceans cover about 70% of Earth. Dot sizes stop growing above "
               f"{BIGGEST_DOT} × 10¹⁰ J so the largest ones don't hide the rest.")


def per_year_page(df):
    st.header("2. How many fireballs were detected each year?")

    choice = st.sidebar.radio("Hemisphere", ["Both", "Northern", "Southern"])

    if choice == "Both":
        counts = df.pivot_table(index="year", columns="hemisphere",
                                values="energy", aggfunc="count", fill_value=0)
        fig = make_bar_chart(counts, "Fireballs detected per year, by hemisphere",
                             "Year", "Number of fireballs",
                             color=["steelblue", "darkorange"])
    else:
        counts = df[df["hemisphere"] == choice]["year"].value_counts().sort_index()
        fig = make_bar_chart(counts, f"Fireballs detected per year, {choice} Hemisphere",
                             "Year", "Number of fireballs")

    st.pyplot(fig)

    st.caption(
        "**Careful:** the low counts before about 2005 don't mean fewer fireballs "
        "happened. The sensors that spot them weren't reporting as much yet, so "
        "earlier years are missing many events."
    )

    st.subheader("Northern vs. Southern: total count")

    #[LOOP_VS_PANDAS] IDENTIFY & EXPLAIN – per_year_page: compare loop-and-dictionary counts with pandas
    # This section was written by AI, but it demonstrates the required comparison.
    # The loop counts each hemisphere one row at a time and stores the totals in
    # a dictionary. Then value_counts() gets the same totals with pandas. For
    # example, if the rows are Northern, Southern, Northern, both methods should
    # return Northern=2 and Southern=1. The table displays both results and the
    # check below confirms whether they match.
    # Count fireballs in each hemisphere with a loop and a dictionary
    loop_counts = {}
    for hemi in df["hemisphere"]:
        if hemi in loop_counts:
            loop_counts[hemi] = loop_counts[hemi] + 1
        else:
            loop_counts[hemi] = 1

    # Count them again with pandas
    pandas_counts = df["hemisphere"].value_counts()

    # Show both side by side and check that they agree
    compare = pd.DataFrame({
        "Loop + dictionary": loop_counts,
        "pandas value_counts()": pandas_counts,
    })
    st.table(compare)

    if compare["Loop + dictionary"].equals(compare["pandas value_counts()"]):
        st.success("Both ways give the same counts.")
    else:
        st.error("The two counts don't match. Check the loop.")


def most_powerful_page(df):
    st.header("3. What were the most powerful fireballs?")

    how_many = st.sidebar.slider("How many to show", 3, 25, 10)
    skip_russia = st.sidebar.checkbox("Leave out the 2013 Russia fireball", value=False)

    data = df
    if skip_russia:
        data = df[df["energy"] < 30000]

    top = data.sort_values("energy", ascending=False).head(how_many)

    table = top[["date", "location", "energy", "impact-e"]].copy()
    table["date"] = table["date"].dt.strftime("%Y-%m-%d")
    table.columns = ["Date", "Location", "Radiated energy (10¹⁰ J)", "Impact energy (kt)"]
    table.index = range(1, len(table) + 1)
    st.dataframe(table)

    chart_data = top.set_index(top["date"].dt.strftime("%Y-%m-%d"))["impact-e"]
    chart_data = chart_data.iloc[::-1]          # biggest at the top of the chart
    fig = make_bar_chart(chart_data, f"Top {how_many} fireballs by impact energy",
                         "Impact energy (kilotons of TNT)", "Date",
                         color="firebrick", horizontal=True)
    st.pyplot(fig)

    if not skip_russia:
        st.caption("The 2013 fireball over Chelyabinsk, Russia is so much bigger than "
                   "the rest that the other bars look tiny. Tick the box in the "
                   "sidebar to leave it out and compare the others.")

    #[MANUAL_CALC] AUGMENT – most_powerful_page: calculate the maximum with my own loop
    # I wrote this loop to find the highest energy without using pandas .max().
    # It starts with the first energy value, checks each value, and keeps the
    # largest one found so far. For example, with 10, 50, and 30, biggest starts
    # at 10, changes to 50, and stays 50 when the loop reaches 30. I then compare
    # my result with pandas .max() to check that both methods agree.

    # Drop any blank energy values just in case one is missing, because a blank
    # value would mess up my comparisons
    energies = df["energy"].dropna()

    # Start with the first energy as my "biggest so far"
    biggest = energies.iloc[0]

    # Look at each fireball's energy
    for e in energies:
        # If this one is bigger than my current biggest, remember it instead
        if e > biggest:
            biggest = e

    # Get pandas' answer the quick way
    pandas_max = df["energy"].max()

    # Show both answers on the page
    st.write("Biggest energy found by my loop:", biggest)
    st.write("Biggest energy found by pandas .max():", pandas_max)

    favorites_section(top)


#[FILE_IO] IDENTIFY & EXPLAIN – save_favorite(), load_favorites(), favorites_section(): save and read favorites in a CSV file
# These functions were written by AI; I did not add or rewrite them. They
# demonstrate file input and output in the app. save_favorite() appends a
# selected fireball to favorites.csv, and load_favorites() reads the saved
# entries back. For example, saving a fireball dated 2013-02-15 writes its date,
# energy, and location to the file so it can appear in the favorites section
# the next time the app loads.
def save_favorite(row):
    """Add one fireball (date, energy, location) to the favorites file."""
    is_new_file = not os.path.exists(FAVORITES_FILE)
    with open(FAVORITES_FILE, "a") as file:
        if is_new_file:
            file.write("date,energy,location\n")
        # energy goes before location, because location has its own comma in it
        file.write(f"{row['date']},{row['energy']},{row['location']}\n")


def load_favorites():
    """Read the favorites file and return a list of lines (without the header)."""
    try:
        with open(FAVORITES_FILE, "r") as file:
            lines = file.readlines()
    except FileNotFoundError:
        return []
    return [line.strip() for line in lines[1:] if line.strip() != ""]


def favorites_section(top):
    st.subheader("⭐ My favorite fireballs")

    choices = top["date"].dt.strftime("%Y-%m-%d").tolist()
    picked = st.selectbox("Pick a fireball from the table", choices)

    if st.button("Save to favorites"):
        row = top[top["date"].dt.strftime("%Y-%m-%d") == picked].iloc[0]
        saved = load_favorites()
        already_saved = False
        for line in saved:
            if line.startswith(picked):
                already_saved = True
        if already_saved:
            st.info(f"{picked} is already in your favorites.")
        else:
            save_favorite({"date": picked, "location": row["location"],
                           "energy": row["energy"]})
            st.success(f"Saved {picked} to favorites.")

    favorites = load_favorites()
    if len(favorites) == 0:
        st.write("No favorites saved yet.")
    else:
        for line in favorites:
            date, energy, location = line.split(",", 2)
            st.write(f"- **{date}**: {location}, energy {energy} × 10¹⁰ J")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    st.set_page_config(page_title="Fireball Explorer", page_icon="☄️", layout="wide")

    try:
        df = load_data(DATA_FILE)
    except FileNotFoundError:
        st.error(f"Couldn't find {DATA_FILE}. Make sure it's in the same folder as app.py.")
        return

    pages = {
        "Home": home_page,
        "Map": map_page,
        "Fireballs per year": per_year_page,
        "Most powerful": most_powerful_page,
    }
    page = st.sidebar.radio("Go to", list(pages.keys()))
    st.sidebar.divider()
    pages[page](df)


main()