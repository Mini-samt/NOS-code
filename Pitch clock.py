from pitchclock import ETInterval, ToneClock

path = r"C:\Users\addiss01\OneDrive - BBC\Desktop\NOS code\NOS.output.txt"

file = open(path, "r")
for line in file:
    line = line.strip()

scale_null = [ETInterval(s) for s in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]]
scale = [ETInterval(s) for s in list(line)]

clock = ToneClock(
    filled_dots=scale,
    empty_dots=scale_null,
    angles=[scale[0], scale_null[0]],
)

clock.save(r"C:\Users\addiss01\OneDrive - BBC\Desktop\NOS code/major_comparison.png")