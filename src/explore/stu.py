import json
from collections import Counter
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

NZ_TZ = ZoneInfo("Pacific/Auckland")

FILE = "data/raw/tripupdates/tripupdates_20261103T065515Z.json"

stu_updates = Counter()
delay_counts = Counter()
size_counts = Counter()
agree = Counter()
future_buckets = Counter()


def analyse_trip_start_times(trip_update):

    timestamp = trip_update.get("timestamp")

    trip = trip_update.get("trip") or {}
    start_date = trip.get("start_date")
    start_time = trip.get("start_time")

    if not all([timestamp, start_date, start_time]):
        return "missing_data"

    # start_dt = datetime.strptime(f"{start_date} {start_time}", "%Y%m%d %H:%M:%S").replace(tzinfo=NZ_TZ)
    hours, minutes, seconds = map(int, start_time.split(":"))
    start_dt = datetime.strptime(start_date, "%Y%m%d").replace(tzinfo=NZ_TZ) + timedelta(
        hours=hours, minutes=minutes, seconds=seconds
    )

    start_epoch = start_dt.timestamp()
    mins_until_start = (start_epoch - timestamp) / 60
    # mins_until_start = (start_dt.timestamp() - timestamp) / 60

    if mins_until_start < 0:
        return "already_started"
    elif mins_until_start < 30:
        return "within_30m"
    elif mins_until_start < 60:
        return "within_1h"
    elif mins_until_start < 180:
        return "within_3h"
    else:
        return "more_than_3h"


def bucket(delay):
    if delay is None:
        return "missing"
    if delay == 0:
        return "zero"
    return "late" if delay > 0 else "early"


def size_bucket(d):
    a = abs(d)
    if a <= 60:
        return "within 1 min"
    if a <= 300:
        return "1-5 min"
    if a <= 1800:
        return "5-30 min"
    return "over 30 min"


with open(FILE, encoding="utf-8", mode="r") as f:
    data = json.load(f)

    entity_count = 0
    delay = None

    for entity in data["response"]["entity"]:
        # ❯ cat $FILE | jq '.response.entity[0].trip_update| type'
        # "object",  so use None instead of {} dict
        trip_update = entity.get("trip_update")
        entity_count += 1

        if trip_update is None:
            stu_updates["trip_update_missing"] += 1
            continue

        # future_buckets.update(analyse_trip_start_times(trip_update))
        future_buckets[analyse_trip_start_times(trip_update)] += 1

        stu = trip_update.get("stop_time_update")

        if stu is None:
            stu_updates["stop_time_update_missing"] += 1
            print("Odd entity_count array number is: ", entity_count - 1)
            print(json.dumps(entity, ensure_ascii=False, separators=(",", ":"), indent=2))
        else:
            stu_updates[type(stu).__name__] += 1

        # ❯ cat $FILE | jq '.response.entity[0].trip_update.delay| type'
        # "number"
        delay = trip_update.get("delay")
        delay_counts[bucket(delay)] += 1

        # Do trip_update.delay and arrival.delay agree?
        arrival_delay = None
        if isinstance(stu, dict):
            arrival_delay = (stu.get("arrival") or {}).get("delay")

        if arrival_delay is not None:
            agree["same" if arrival_delay == delay else "differ"] += 1

        # arrival_delay = (stu.get("arrival") or {}).get("delay")
        # if arrival_delay is not None:
        #     agree["same" if arrival_delay == delay else "differ"] += 1

        if delay is not None:
            # inside the loop, when delay is not None:
            sign = "late" if delay > 0 else "early" if delay < 0 else "zero"
            size_counts[(sign, size_bucket(delay))] += 1

    print("missing trips:", stu_updates["trip_update_missing"])
    print("missing stop time updates:", stu_updates["stop_time_update_missing"])
    print("delay counts:")
    for delay_type, count in delay_counts.most_common():
        print(f"  {count}: {delay_type}")
    print("size counts:")
    for (sign, size), count in size_counts.most_common():
        print(f"  {count}: {sign} - {size}")
    # effects = [
    #     entity["alert"]["effect"]
    #     for entity in data["response"]["entity"]
    # ]

    # [
    #     expression
    #     for item in collection
    # ]

    # print("Effects" + str(Counter(effects)))
    # # print("Effects raw" + str(effects))

    # effect_counts = Counter(effects)
    # for effect, count in effect_counts.most_common():
    #     print(f"{count:4} {effect}")
    print("Agreement between trip_update.delay and arrival.delay:")
    for agreement, count in agree.most_common():
        print(f"  {count}: {agreement}")

    print("Trip update types:")
    for t, count in stu_updates.most_common():
        print(f"{count:4} {t}")

    print("\nTrip start timing:")
    for label, count in future_buckets.most_common():
        print(f"{count}: {label}")
