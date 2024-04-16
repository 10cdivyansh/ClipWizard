# Video to Highlight generation

## Setup
- Clone the repository using `git clone -b v2 https://gitlab.com/prateek.joshi1/video-to-highlight.git`
- To sync with remote changes, pull using `git pull`

### Using docker
- Ensure docker daemon is running. If docker is not installed, download from [here](https://qubitpi.github.io/docker-docs/desktop/install/windows-install/).
- In `docker-compose.yml` change the volumes to the path where you have cloned this repository instead.
    ```
    ...
    volumes:
        - <path/to/repo>:/highlight-detection
    ```
- In `config.yml`, change `projectDir` to the path where you cloned this repository. (same as above)
    ```
    ...
    projectDir: '<path/to/repo>'
    ...
    ```
- Create a file `example.env` with all the required variables (contact dev for support if needed), and create an empty `.env` file if not present already.
- Build the images using docker compose as `docker compose build`

### Using conda
- If not installed, download and install [miniconda](https://docs.anaconda.com/free/miniconda/miniconda-install/). 
- Create a conda environment using `conda env create -f environment.yml`<br/>
<b>Note: Please make sure to run this in a windows environment!</b>
- Start the environment using `conda activate highlight-detection`

### Using PIP (not recommended)
- Use `python=3.11.4` for matching dev environment.
- Run `pip install -r requirements-latest.txt`
- Download and install [ffmpeg](https://ffmpeg.org/download.html). Confirm installation by running `ffmpeg -version`.

## Usage
- In <b>docker environment</b>, run:<br/>
    `docker compose up non-api`<br/>
    if you want to run the version without cricket api, and<br/>
    `docker compose up cricket`<br/>
    if you want to run the version with cricket api.
- Otherwise, run:
    `python main_mp_cricket_api.py config.yaml`<br/>
    if you want to run the version with cricket api, and <br/>
    `python main_mp_no_api.py config.yaml`<br/>
    if you want to run the version without cricket api.