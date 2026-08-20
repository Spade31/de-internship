import csv
from collections import Counter

def load_trips(file_path):
    with open(file_path, mode='r', encoding = "utf-8") as f:
        return list(csv.DictReader(f))


def calculate_metrics(trips):
    if not trips:
        return 0, 0.0, "N/A"

    fares = [float(row["fare"]) for row in trips ]
    hours = [row["pickup_datetime"].split()[1][:2] for row in trips]

    total_trips = len(trips)
    average_fare = sum(fares) / total_trips
    most_common_hour = Counter(hours).most_common(1)[0][0]
    return total_trips, average_fare, most_common_hour

def display_metrics(total_trips, average_fare, most_common_hour):
    print(f"Total Trips: {total_trips}")
    print(f"Average Fare: ${average_fare:.2f}")
    print(f"Most Common Pickup Hour: {most_common_hour}")

if __name__ == "__main__":
    trips = load_trips("trips.csv")
    display_metrics(*calculate_metrics(trips))


