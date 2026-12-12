# main.py

import argparse
import os
from dotenv import load_dotenv
from filament_calculations import (
    calculate_cost,
    calculate_mass_per_meter,
    get_spools,
    parse_filament_input,
    spool_initial_weight,
    spool_price,
)
from snapshot_utils import compare_snapshots, save_snapshot

def main():
    # Load environment variables from .env file
    load_dotenv()

    # Configuration
    # Read the Spoolman API URL from the environment variable or use the default
    SPOOLMAN_API_URL = os.getenv("SPOOLMAN_API_URL", "http://localhost:7912/api/v1")
    API_KEY = os.getenv("SPOOLMAN_API_KEY")  # Optional; sent as a Bearer token when set

    parser = argparse.ArgumentParser(description="Filament Cost Calculator")
    parser.add_argument(
        "--snapshot",
        action="store_true",
        help="Take a snapshot of the current state of all filaments."
    )
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=('SNAPSHOT1', 'SNAPSHOT2'),
        help="Compare two snapshots by providing two snapshot file paths."
    )
    args = parser.parse_args()
    if args.snapshot:
        try:
            # Include archived spools so usage of spools finished between snapshots isn't lost
            spools = get_spools(SPOOLMAN_API_URL, API_KEY, include_archived=True)
            if not spools:
                print("No spools found to snapshot.")
                return
            
            save_snapshot(spools)

        except Exception as e:
            print(f"An error occurred: {e}")
    elif args.compare:
        # Compare two snapshot files
        snapshot1, snapshot2 = args.compare
        compare_snapshots(snapshot1, snapshot2)
    else:
        try:
            spools = get_spools(SPOOLMAN_API_URL, API_KEY)
            
            if not spools:
                print("No spools found.")
                return

            # Assign IDs to spools for easy selection
            spool_dict = {}
            print("Available Spools:")
            for idx, spool in enumerate(spools, start=1):
                spool_id = spool['id']
                spool_name = spool['filament']['name']
                spool_price_value = spool_price(spool)
                spool_material = spool['filament'].get('material', 'Unknown')
                spool_color = spool['filament'].get('color_hex', 'Unknown')
                print(f"{idx}. {spool_name} (ID: {spool_id}) Price: ${spool_price_value:.2f} Material: {spool_material} Color: {spool_color}")
                spool_dict[str(idx)] = spool # Mapping the selection number to the spool

            total_cost = 0.0
            summary = []
            another = 'y'

            while another.lower() == 'y':
                spool_choice = input("\nSelect a spool by number: ").strip()
                selected_spool = spool_dict.get(spool_choice)
                if not selected_spool:
                    print("Invalid selection. Please try again.")
                    continue

                # Extract necessary data from selected_spool
                spool_cost = spool_price(selected_spool)  # Price you paid for the spool
                spool_weight = spool_initial_weight(selected_spool)  # Total filament weight when new (grams)
                remaining_weight = selected_spool.get('remaining_weight')  # Remaining filament weight (grams), may be null

                spool_name = selected_spool['filament']['name']
                spool_material = selected_spool['filament'].get('material', 'Unknown')
                diameter_mm = float(selected_spool['filament'].get('diameter', 1.75))  # Default to 1.75 mm if not provided
                density = float(selected_spool['filament'].get('density', 1.24))  # Default PLA density if not provided

                print(f"\nSelected Spool: {spool_name}")
                print(f"Spool Cost: ${spool_cost:.2f}")
                if remaining_weight is not None:
                    print(f"Remaining Filament Weight: {remaining_weight:.2f} grams")
                print(f"Material: {spool_material}, Diameter: {diameter_mm} mm, Density: {density} g/cm³")

                # Calculate mass per meter
                mass_per_meter = calculate_mass_per_meter(diameter_mm, density)
                #print(f"Estimated Mass per Meter: {mass_per_meter:.4f} g/m")

                # Prompt user for filament usage
                filament_input = input("Enter filament used for the print (e.g., '100g' or '1.34m'): ").strip()
                try:
                    filament_value, unit = parse_filament_input(filament_input)
                except ValueError as e:
                    print(f"Error: {e}")
                    continue

                if unit == 'g':
                    filament_used_grams = filament_value
                elif unit == 'm':
                    filament_used_grams = filament_value * mass_per_meter
                else:
                    print("Invalid unit. Please enter a valid value with 'g' for grams or 'm' for meters.")
                    continue

                # Warn only: the usage may already be deducted in Spoolman (e.g. by Moonraker after the print)
                if remaining_weight is not None and filament_used_grams > remaining_weight:
                    print("Warning: Filament used exceeds remaining spool weight in Spoolman.")

                if spool_weight <= 0:
                    print("Error: Spool has no initial weight set in Spoolman (spool or filament); cannot calculate cost.")
                    continue

                print_cost = calculate_cost(filament_used_grams, spool_weight, spool_cost)
                print(f"Cost for this print: ${print_cost:.2f}")
                total_cost += print_cost

                # Add to summary
                summary.append({
                    'spool_name': spool_name,
                    'filament_used': filament_value,
                    'unit': unit,
                    'cost': print_cost
                })

                another = input("\nDo you want to add another spool? (y/n): ")

            # Display the summary
            print("\nSummary of Filament Usage:")
            print("{:<30} {:>15} {:>10} {:>15}".format('Spool Name', 'Filament Used', 'Unit', 'Cost'))
            print("-" * 75)
            for item in summary:
                print("{:<30} {:>15.2f} {:>10} {:>15.2f}".format(
                    item['spool_name'],
                    item['filament_used'],
                    item['unit'],
                    item['cost']
                ))
            print("-" * 75)
            print("{:<30} {:>40.2f}".format('Total Cost:', total_cost))

        except Exception as e:
            print(f"An error occurred: {e}")

if __name__ == "__main__":
    main()