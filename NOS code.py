#NOS code

# Input NOI:
# 5, 7, 8, 9, 10, 11, 13, 14, 15, 16

import numpy as np
import ast
from collections import defaultdict

Binary_nums = []

path = r"C:\Users\addiss01\OneDrive - BBC\Desktop\NOS code\NOS.1.txt"
path2 = r"C:\Users\addiss01\OneDrive - BBC\Desktop\NOS code\NOS.2.txt"
path3 = r"C:\Users\addiss01\OneDrive - BBC\Desktop\NOS code\NOS.3.txt"
path4 = r"C:\Users\addiss01\OneDrive - BBC\Desktop\NOS code\NOS.output.txt"
path5 = r"C:\Users\addiss01\OneDrive - BBC\Desktop\NOS code\NOS.4.txt"

def choose_noi():
    noi = (5, 7, 8, 9, 10, 11, 13, 14, 15, 16, 18)

    while True:
        select_noi = int(input("Select a NOI: "))

        if select_noi in noi:
            return select_noi

        print("Selected NOI not valid")


def generate_A01(select_noi):
    AA = [0] * select_noi
    AB = [0] * select_noi

    AB.append(select_noi)

    AC = AB
    A0 = AC + AA

    if len(A0) > select_noi:
        A0.pop()

    A1 = [i for i in range(select_noi * 2)]

    return A0, A1


def generate_binary(select_noi, Binary_nums):
    width = select_noi - 1

    for i in range(2 ** width):
        bits = [int(bit) for bit in format(i, f'0{width}b')]
        Binary_nums.append([0] + bits + [0] + bits)

    return Binary_nums


def generate_scales(Binary_nums, A0, A1):
    scales = []

    for row in Binary_nums:
        scale = []

        for i, bit in enumerate(row):
            if bit == 0:
                scale.append(A0[i])
            else:
                scale.append(A1[i])

        scales.append(scale)

    return scales


def clean_scales(scales):
    result = []

    for scale in scales:
        new_scale = []

        for note in scale:
            if note != 0:
                new_scale.append(note)

        new_scale.insert(0, 0)
        result.append(new_scale)

    return result


def group_scales(scales_clean):
    grouped = defaultdict(list)

    for scale in scales_clean:
        grouped[len(scale)].append(scale)

    return dict(grouped)


def delta_scales(scales_clean, select_noi):
    result = []

    for scale in scales_clean:
        intervals = []

        for i in range(len(scale) - 1):
            intervals.append(scale[i + 1] - scale[i])

        intervals.append((2 * select_noi) - scale[-1])

        result.append(intervals)

    return result


def delta_grouped_scales(scales_group, select_noi):
    grouped_intervals = {}

    for length, scales in scales_group.items():
        interval_sets = []

        for scale in scales:
            intervals = []

            for i in range(len(scale) - 1):
                intervals.append(scale[i + 1] - scale[i])

            intervals.append((2 * select_noi) - scale[-1])

            interval_sets.append(intervals)

        grouped_intervals[length] = interval_sets

    return grouped_intervals


def Output(output):
    with open(path, "a") as file:
        file.write(str(output) + "\n")


def Split_list(grouped_intervals):
    for _, interval_sets in grouped_intervals.items():
        for intervals in interval_sets:
            Output(intervals)


def rotate_scale(arrToSlice):
    slicedArr = []

    highestNum = max(arrToSlice)

    positions = np.where(np.array(arrToSlice) == highestNum)[0]

    i = len(arrToSlice)

    while len(positions) > 0 and (i - 1) in positions:
        positions = np.delete(positions, len(positions) - 1)
        i -= 1

    if len(positions) > 0:
        finalPosition = positions[-1]

        slicedArr = (
            arrToSlice[finalPosition + 1:]
            + arrToSlice[:finalPosition + 1]
        )
    else:
        slicedArr = arrToSlice

    with open(path2, "a") as file:
        file.write(str(slicedArr) + "\n")

    return slicedArr


def sendtoslice():
    with open(path, "r") as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            arrToSlice = ast.literal_eval(line)
            rotate_scale(arrToSlice)



def clear_dupe():
    lines_seen = set() # holds lines already seen
    outfile = open(path3, "w")
    for line in open(path2, "r"):
        if line not in lines_seen: # not a duplicate
            outfile.write(line)
            lines_seen.add(line)
    outfile.close()

def cull_scales():
    with open(path5, "w") as outfile:
        with open(path3, "r") as infile:
            for line in infile:
                intervals = ast.literal_eval(line.strip())

                scale_culled = intervals[:(len(intervals) // 2) - 1]

                outfile.write(str(scale_culled) + "\n")


def revert_scales():
    with open(path4, "w") as outfile:
        with open(path5, "r") as infile:
            for line in infile:
                intervals = ast.literal_eval(line.strip())

                scale_reverted = [0]

                for interval in intervals:
                    scale_reverted.append(scale_reverted[-1] + interval)

                outfile.write(str(scale_reverted) + "\n")


# ---------------- MAIN ---------------- #

# Clear output files
open(path, "w").close()
open(path2, "w").close()
open(path3, "w").close()
open(path4, "w").close()
open(path5, "w").close()


select_noi = choose_noi()

A0, A1 = generate_A01(select_noi)

Binary_nums = generate_binary(select_noi, Binary_nums)

scales = generate_scales(Binary_nums, A0, A1)
print("scales generated")

scales_clean = clean_scales(scales)
print("scales cleaned")

scales_group = group_scales(scales_clean)
print("scales grouped")

intervals = delta_scales(scales_clean, select_noi)
print("intervals calculated")

grouped_intervals = delta_grouped_scales(scales_group, select_noi)

#print(grouped_intervals)

Split_list(grouped_intervals)

sendtoslice()
print("scales ordered")

clear_dupe()
print("dupes cleared")

cull_scales()
print("scales halved")

revert_scales()
print("finished")