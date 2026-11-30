import streamlit as st
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np
import pandas as pd

##Set your colour palette

BG_COLOR = '#f4f6f9'
CARD_BG = '#ffffff'
BORDER_COLOR = '#dce1e8'
PRIMARY_BLUE = '#2b5c8f'
TEAL_GREEN = '#1b9e77'
AMBER_ORANGE = '#d95f02'
PURPLE_ACCENT = '#7570b3'
PINK_ACCENT = '#e7298a'
DARK_TEXT = '#1a202c'
MUTED_TEXT = '#5a677d'
plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
plt.rcParams['axes.edgecolor'] = '#cbd5e1'
plt.rcParams['axes.linewidth'] = 0.8

# Configure Streamlit page
st.set_page_config(
    page_title="Urban Pulse Dashboard",
    page_icon="🏙️",
    layout="wide"
)

st.title("🏙️ URBAN PULSE")
st.subheader(
    "Citizen Complaint Intelligence & Resolution Analytics"
)

st.markdown(
    "Portfolio Visual Suite | Volume, Demand Drivers, "
    "Agency Load & Temporal Trends"
)
st.link_button(
    "Go to Page 2 ➡️",
    "http://localhost:8503"
)
