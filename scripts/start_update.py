#!/usr/bin/env python3

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from pathlib import Path
import shutil
from datetime import datetime, timezone

from download import download
from reorganise import reorganise
from copy_matching_georefs import copy_matching_georefs
from copy_similar_georefs_gui import copy_similar_georefs_gui
from status import status
from src.airac import Airac
from src.utils import airac_to_path, get_team_avitab_zip_paths, download_zip

MIN_COMPLETE_AIRAC_PDFS = 900


def is_georef_available(airac1, airac2):
    try:
        (url, zip_path, extract_dir) = get_team_avitab_zip_paths(airac1, airac2)  
        download_zip(url, zip_path)
        return True
    except:
        return False

def print_heading(msg):
    print("\n" '\033[4m' + msg + '\033[0m')

def build_prev_airac(airac_prev, airac_new, airac_prev_dir):
    if is_georef_available(airac_prev, airac_new):
        print(f"\nWARNING: Georef zip for {airac_prev}_{airac_new} already exists in TeamAvitab.")
        print(f"Does {airac_new} really need update?")
        print(f"Continuing anyway ...")
        
    print_heading(f"Download previous AIRAC {airac_prev} charts into {airac_prev_dir} ...")
    print(f"Cmdline equivalent : './scripts/download.py {airac_prev}'")
    download(str(airac_prev))

    print_heading(f"Reorganise charts in {airac_prev_dir} ...")
    print(f"Cmdline equivalent : './scripts/reorganise.py {airac_prev_dir.relative_to(Path.cwd())}'")
    reorganise(airac_prev_dir)

    print_heading("Copying hash matching georefs")
    print(f"from TeamAvitab avitab_georefs repo on github")
    print(f"  to {airac_prev_dir}")
    print(f"Cmdline equivalent : './scripts/copy_matching_georefs.py TeamAvitab {airac_prev_dir.relative_to(Path.cwd())}'")
    got_all_jsons = copy_matching_georefs("TeamAvitab", airac_prev_dir)
    print()
    
    if not got_all_jsons:
        print(f"\nIdeally, ALL georeference-able aerodrome charts in {airac_prev_dir}")
        print(f"should have had a georef json copied in (e.g. from TeamAvitab), but the copy was incomplete")
        print(f"Please check AIRAC cycle and geoereference dir.")
        print(f"Or, if running an atypical use-case, you'll need to run the scripts individually")
        raise FileNotFoundError(f"Insufficient georef .json files for {airac_prev_dir}")


def prepare_airac(airac_dir, airac_label, build_airac):
    if airac_dir.exists():
        if airac_dir.is_symlink() or not airac_dir.is_dir():
            raise NotADirectoryError(f"{airac_label.capitalize()} AIRAC path is not a directory: {airac_dir}")

        airac_status = status(airac_dir, print_output=False)
        if (
            airac_status.total_pdfs > MIN_COMPLETE_AIRAC_PDFS
            and airac_status.total_georeferenced == airac_status.total_pdfs
            and airac_status.total_hash_mismatches == 0
        ):
            print(
                f"Using existing {airac_label} AIRAC charts in {airac_dir}: "
                f"{airac_status.total_pdfs} PDFs, all georeferenced."
            )
            return True
        else:
            print(
                f"Existing {airac_label} AIRAC charts in {airac_dir} are incomplete: "
                f"{airac_status.total_pdfs} PDFs, "
                f"{airac_status.total_georeferenced} georeferenced, "
                f"{airac_status.total_missing_json} missing georef JSON files, "
                f"{airac_status.total_hash_mismatches} hash mismatches."
            )
            response = input(
                f"Clean out {airac_dir} and rebuild the {airac_label} AIRAC charts? [y/N]: "
            )
            if response.strip().lower() not in ("y", "yes"):
                print(f"Update cancelled; {airac_label} AIRAC charts were not changed.")
                return False

            print(f"Removing existing charts from {airac_dir} ...")
            shutil.rmtree(airac_dir)
            build_airac()
    else:
        build_airac()
    return True


def build_new_airac(airac_prev_dir, airac_new, airac_new_dir):
    print_heading(f"Download new AIRAC {airac_new} charts into {airac_new_dir} ...")
    print(f"Cmdline equivalent : './scripts/download.py {airac_new}'")
    download(str(airac_new))

    print_heading(f"Reorganise charts in {airac_new_dir} ...")
    print(f"Cmdline equivalent : './scripts/reorganise.py {airac_new_dir.relative_to(Path.cwd())}'")
    reorganise(airac_new_dir)

    print_heading("Copying hash matching georefs")
    print(f"from {airac_prev_dir}")
    print(f"  to {airac_new_dir}")
    print(f"Cmdline equivalent : './scripts/copy_matching_georefs.py {airac_prev_dir.relative_to(Path.cwd())} {airac_new_dir.relative_to(Path.cwd())}'")
    got_all_jsons = copy_matching_georefs(airac_prev_dir, airac_new_dir)
    print()
    
    if got_all_jsons:
        return
        
    print_heading("Starting interactive UI to selectively copy georefs in similar PDFs")
    print(f"Cmdline equivalent : './scripts/copy_similar_georefs_gui.py {airac_prev_dir.relative_to(Path.cwd())} {airac_new_dir.relative_to(Path.cwd())}'")
    copy_similar_georefs_gui(airac_prev_dir, airac_new_dir)

    print_heading("Status:")
    print(f"Cmdline equivalent : './scripts/status.py {airac_new_dir.relative_to(Path.cwd())}'")
    status(airac_new_dir)


def start_update(airac_cycle):
    airac_new = Airac.from_identifier(airac_cycle)
    airac_prev = airac_new.get_previous()
    airac_new_dir = airac_to_path(airac_new)
    airac_prev_dir = airac_to_path(airac_prev)

    if not prepare_airac(
        airac_prev_dir,
        "previous",
        lambda: build_prev_airac(airac_prev, airac_new, airac_prev_dir),
    ):
        return

    prepare_airac(
        airac_new_dir,
        "new",
        lambda: build_new_airac(airac_prev_dir, airac_new, airac_new_dir),
    )


def guess_airac_cycle():
    curr_airac = Airac.from_instant(datetime.now(timezone.utc))
    prev_airac = curr_airac.get_previous()
    prevm1_airac = prev_airac.get_previous()
    next_airac = curr_airac.get_next()
    nextp1_airac = next_airac.get_next()
    print(f"\nCurrent AIRAC {curr_airac.description()}\n")
    print("UK NATS AIP should also have chart downloads for:")
    print(f"Next    AIRAC {next_airac.description()}")
    print(f"Next+1  AIRAC {nextp1_airac.description()}")
    print("UK NATS AIP might still have chart downloads for:")
    print(f"Prev    AIRAC {prev_airac.description()}")

    print("\nTeamAvitab georefs available:")
    prevm1_prev_avail = is_georef_available(prevm1_airac, prev_airac)
    print(f"Georefs for {prevm1_airac}_{prev_airac} {"" if prevm1_prev_avail else "not "}released")
    prev_curr_avail = is_georef_available(prev_airac, curr_airac)
    print(f"Georefs for {prev_airac}_{curr_airac} {"" if prev_curr_avail else "not "}released")
    curr_next_avail = is_georef_available(curr_airac, next_airac)
    print(f"Georefs for {curr_airac}_{next_airac} {"" if curr_next_avail else "not "}released")
    next_nextp1_avail = is_georef_available(next_airac, nextp1_airac)
    print(f"Georefs for {next_airac}_{nextp1_airac} {"" if next_nextp1_avail else "not "}released")

    print("")
    if next_nextp1_avail:
        nextp2_airac = nextp1_airac.get_next()
        print(f"All georefs up to date on TeamAvitab")
        print(f"Wait for NATS AIP to shift to AIRAC {next_airac.description()} for AIRAC {nextp2_airac} to be available")
        sys.exit(0)

    if curr_next_avail:
        return nextp1_airac
    elif prev_curr_avail:
        return next_airac
    elif prevm1_prev_avail:
        print(f"WARNING - the charts for AIRAC {prev_airac} might no longer be downloadable from NATS AIP ...")
        return curr_airac
    else:
        print(f"Need to update to AIRAC {curr_airac}")
        print(f"Previous AIRAC {prev_airac} - no TeamAvitab georefs released")
        print(f"Download an alternative source of georefs and run scripts individually")
        sys.exit(0)


def main() -> None:
    if len(sys.argv) > 2:
        print(f"Usage: {sys.argv[0]} [4digit_airac_id]")
        sys.exit(1)
        
    if len(sys.argv) == 2:
        airac = sys.argv[1]
    else:
        airac = str(guess_airac_cycle())
        print(f"Starting update for AIRAC {airac}")

    try:
        start_update(airac)
    except Exception as e:
        print(e)
    except KeyboardInterrupt:
        print("\nQuit - WARNING : charts may be left in an inconsistent state")
        
        
if __name__ == "__main__":
    main()
