import numpy as np
import pandas as pd

ROOMS = {
    "Library": (21.0, 17.5, 45),
    "Computer Lab": (22.5, 18.0, 40),
    "Lecture Hall": (20.5, 16.5, 48),
}


def make_dataset(days: int = 7, freq_minutes: int = 5, seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    times = pd.date_range("2026-11-02 00:00", periods=days * 24 * 60 // freq_minutes, freq=f"{freq_minutes}min")
    hours = times.hour + times.minute / 60
    weekday = times.day_of_week < 5
    rows = []
    for room, (day_temp, night_temp, base_hum) in ROOMS.items():
        heating = np.clip((hours - 6.5) / 1.5, 0, 1) * np.clip((19.5 - hours) / 1.5, 0, 1) * weekday
        target = night_temp + (day_temp - night_temp) * heating
        occupancy_gain = 1.2 * np.exp(-((hours - 13) / 2.5) ** 2) * weekday
        noise = np.cumsum(rng.normal(0, 0.03, len(times)))
        noise -= np.convolve(noise, np.ones(288) / 288, mode="same")
        temp = target + occupancy_gain + noise + rng.normal(0, 0.08, len(times))
        humidity = base_hum + 6 * occupancy_gain - 1.5 * heating + rng.normal(0, 0.8, len(times))
        rows.append(pd.DataFrame({"timestamp": times, "room": room,
                                  "temperature_c": temp.round(2), "humidity_pct": humidity.round(1)}))
    df = pd.concat(rows, ignore_index=True)

    def spike(room, start, n, delta):
        idx = df.index[(df["room"] == room) & (df["timestamp"] >= pd.Timestamp(start))][:n]
        df.loc[idx, "temperature_c"] += delta

    spike("Computer Lab", "2026-11-03 14:00", 18, 6.0)
    spike("Library", "2026-11-05 10:30", 12, -5.0)
    spike("Lecture Hall", "2026-11-06 22:00", 6, 4.5)
    return df.sort_values(["timestamp", "room"]).reset_index(drop=True)


if __name__ == "__main__":
    data = make_dataset()
    data.to_csv("data.csv", index=False)
    print(f"Saved data.csv with {len(data)} rows, rooms: {', '.join(data['room'].unique())}")
