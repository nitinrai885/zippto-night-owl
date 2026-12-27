# Zippto Night Owl

- `report.pdf`: CFO memo (page 1), data quality, unit economics, 12 answers, experiment, AI judgment
- `sql/`: cleaning and the 12 queries; `experiment.py`: M4 statistics; `app.py`: dashboard

## Reproduce
Unzip the dataset into `data/raw/`, then:

    pip install -r requirements.txt
    python run.py && python experiment.py && python report.py
    streamlit run app.py

Dashboard link: https://zippto-night-owl-976bnuhsjudjvcn5drjwpm.streamlit.app/
