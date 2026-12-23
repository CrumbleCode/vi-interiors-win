// Checks that doors can swing and that nothing solid is in the rooms. test_doorway_panels.py writes what it reads.
//
// usage: doorcheck INPUT        exit status 1 when something is in the way
//   INPUT, all in metres from the interior's origin and along its axes: the counts of stock triangles, of ours, of doors and
//   of rooms as int32; then as doubles 9 for each triangle, 8 for each door (hinge, rotation, 1 or -1 for the way its leaf
//   runs) and 6 for each room (low, high).
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define LEAF_WIDE 1.10 // metres, as are all lengths here
#define LEAF_HALF_THICK 0.02
#define LEAF_HIGH 2.20
#define HINGE_ROOM 0.10 // by the hinge, left out: it sits in the frame
#define LEAF_REACH 2.5  // from the hinge, more than any corner of a leaf
#define SAMPLES 23      // lines over a leaf each way
#define FIRST_ANGLE (-80)
#define LAST_ANGLE 80
#define ANGLE_STEP 10
#define INTO_ROOM 0.12 // how far the building's outer walls may reach into a room
#define MOST_LEFT 0.01 // square metres
#define MOST_NAMED 4
#define MOST_CORNERS 16 // of a triangle clipped by six planes

typedef struct {
	double x, y, z;
} vec;

struct triangle {
	vec corner[3];
};

struct door {
	vec hinge;
	double turn[4], way;
};

struct room {
	double low[3], high[3];
};

static vec sub(vec a, vec b) {
	return (vec){a.x - b.x, a.y - b.y, a.z - b.z};
}

static vec cross(vec a, vec b) {
	return (vec){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}

static double dot(vec a, vec b) {
	return a.x * b.x + a.y * b.y + a.z * b.z;
}

static vec rotated(const double q[4], vec v) {
	vec axis = {q[0], q[1], q[2]}, t = cross(axis, v);
	t = (vec){2 * t.x, 2 * t.y, 2 * t.z};
	vec u = cross(axis, t);
	return (vec){v.x + q[3] * t.x + u.x, v.y + q[3] * t.y + u.y, v.z + q[3] * t.z + u.z};
}

static int crossed(const struct triangle *t, vec start, vec end) {
	vec e1 = sub(t->corner[1], t->corner[0]), e2 = sub(t->corner[2], t->corner[0]), way = sub(end, start), p = cross(way, e2);
	double size = dot(e1, p);
	if (fabs(size) < 1e-12) {
		return 0;
	}
	vec s = sub(start, t->corner[0]), q = cross(s, e1);
	double u = dot(s, p) / size, v = dot(way, q) / size, along = dot(e2, q) / size;
	return u >= 0 && v >= 0 && u + v <= 1 && along >= 0 && along <= 1;
}

static void box_of(const struct triangle *t, double low[3], double high[3]) {
	const double *corner = &t->corner[0].x;
	for (int axis = 0; axis < 3; axis++) {
		low[axis] = fmin(corner[axis], fmin(corner[3 + axis], corner[6 + axis]));
		high[axis] = fmax(corner[axis], fmax(corner[3 + axis], corner[6 + axis]));
	}
}

static int is_near(const struct triangle *t, vec middle) {
	const double *at = &middle.x;
	double low[3], high[3];
	box_of(t, low, high);
	for (int axis = 0; axis < 3; axis++) {
		if (low[axis] > at[axis] + LEAF_REACH || high[axis] < at[axis] - LEAF_REACH) {
			return 0;
		}
	}
	return 1;
}

static vec on_leaf(const struct door *door, double degrees, double across, double thick, double up) {
	double half = degrees * M_PI / 360, swing[4] = {0, 0, sin(half), cos(half)};
	vec p = rotated(door->turn, rotated(swing, (vec){door->way * across, thick, up}));
	return (vec){p.x + door->hinge.x, p.y + door->hinge.y, p.z + door->hinge.z};
}

// Whether the triangles cut any of the lines over the leaf's faces, up and across.
static int is_cut(const struct door *door, double degrees, const struct triangle *near, size_t count) {
	for (int line = 0; line < 4 * SAMPLES; line++) {
		double thick = line & 1 ? LEAF_HALF_THICK : -LEAF_HALF_THICK, share = (line >> 2) / (SAMPLES - 1.0);
		double across = HINGE_ROOM + share * (LEAF_WIDE - HINGE_ROOM), up = share * LEAF_HIGH;
		vec start = line & 2 ? on_leaf(door, degrees, across, thick, 0) : on_leaf(door, degrees, HINGE_ROOM, thick, up);
		vec end = line & 2 ? on_leaf(door, degrees, across, thick, LEAF_HIGH) : on_leaf(door, degrees, LEAF_WIDE, thick, up);
		for (size_t i = 0; i < count; i++) {
			if (crossed(&near[i], start, end)) {
				return 1;
			}
		}
	}
	return 0;
}

static size_t gather(const struct triangle *all, size_t count, vec middle, struct triangle *near) {
	size_t found = 0;
	for (size_t i = 0; i < count; i++) {
		if (is_near(&all[i], middle)) {
			near[found++] = all[i];
		}
	}
	return found;
}

// At how many angles something cuts the leaf.
static int blocked(const struct door *door, const struct triangle *near, size_t count) {
	int angles = 0;
	for (int degrees = FIRST_ANGLE; degrees <= LAST_ANGLE; degrees += ANGLE_STEP) {
		angles += is_cut(door, degrees, near, count);
	}
	return angles;
}

static void name_what_blocks(const struct door *door, const struct triangle *near, size_t count) {
	int named = 0;
	for (size_t i = 0; i < count && named < MOST_NAMED; i++) {
		if (!blocked(door, &near[i], 1)) {
			continue;
		}
		double low[3], high[3];
		box_of(&near[i], low, high);
		printf("        in its way: [%.2f, %.2f, %.2f] to [%.2f, %.2f, %.2f]. If it is of the old doorway, make the box in \"doorways\" hold it whole\n",
		       low[0], low[1], low[2], high[0], high[1], high[2]);
		named++;
	}
}

// Keeps what of a polygon is on one side of a limit along an axis. Gives its new count of corners.
static int clip(double points[MOST_CORNERS][3], int count, int axis, double limit, int side) {
	double kept[MOST_CORNERS][3];
	int left = 0;
	for (int i = 0; i < count; i++) {
		const double *a = points[i], *b = points[(i + 1) % count];
		double before = side * (a[axis] - limit), after = side * (b[axis] - limit);
		if (before >= 0) {
			memcpy(kept[left++], a, sizeof(*kept));
		}
		if (before * after >= 0) {
			continue;
		}
		double share = before / (before - after);
		for (int k = 0; k < 3; k++) {
			kept[left][k] = a[k] + (b[k] - a[k]) * share;
		}
		left++;
	}
	memcpy(points, kept, left * sizeof(*kept));
	return left;
}

// Square metres of a triangle in a room.
static double area_in(const struct triangle *t, const struct room *room) {
	double points[MOST_CORNERS][3];
	int count = 3;
	memcpy(points, t, sizeof(*t));
	for (int axis = 0; axis < 3; axis++) {
		count = clip(points, count, axis, room->low[axis] + INTO_ROOM, 1);
		count = clip(points, count, axis, room->high[axis] - INTO_ROOM, -1);
	}
	if (count < 3) {
		return 0;
	}
	vec sum = {0, 0, 0}, first = {points[0][0], points[0][1], points[0][2]};
	for (int i = 1; i + 1 < count; i++) {
		vec b = {points[i][0], points[i][1], points[i][2]}, c = {points[i + 1][0], points[i + 1][1], points[i + 1][2]};
		vec n = cross(sub(b, first), sub(c, first));
		sum = (vec){sum.x + n.x, sum.y + n.y, sum.z + n.z};
	}
	return sqrt(dot(sum, sum)) / 2;
}

static double solid_in(const struct triangle *all, size_t count, const struct room *room) {
	double area = 0;
	for (size_t i = 0; i < count; i++) {
		area += area_in(&all[i], room);
	}
	return area;
}

static void *read_items(FILE *in, size_t count, size_t size) {
	void *items = malloc(count * size + 1);
	if (!items || fread(items, size, count, in) != count) {
		fprintf(stderr, "the input is too short\n");
		exit(2);
	}
	return items;
}

int main(int argc, char **argv) {
	FILE *in = argc == 2 ? fopen(argv[1], "rb") : NULL;
	int32_t counts[4];
	if (!in || fread(counts, sizeof(*counts), 4, in) != 4 || counts[0] < 0 || counts[1] < 0 || counts[2] < 0 || counts[3] < 0) {
		fprintf(stderr, "usage: %s INPUT\n", argv[0]);
		return 2;
	}
	struct triangle *stock = read_items(in, counts[0], sizeof(*stock)), *ours = read_items(in, counts[1], sizeof(*ours));
	struct door *doors = read_items(in, counts[2], sizeof(*doors));
	struct room *rooms = read_items(in, counts[3], sizeof(*rooms));
	fclose(in);
	struct triangle *near = malloc((counts[0] + (size_t)counts[1] + 1) * sizeof(*near));
	if (!near) {
		return 2;
	}
	int wrong = 0;
	for (int i = 0; i < counts[2]; i++) {
		int before = blocked(&doors[i], near, gather(stock, counts[0], doors[i].hinge, near));
		size_t beside = gather(ours, counts[1], doors[i].hinge, near);
		int after = blocked(&doors[i], near, beside);
		wrong |= after > 0;
		printf("%s  door %d swings freely (angles at which it was blocked: %d; now: %d)\n", after ? "FAIL" : "PASS", i + 1, before, after);
		if (after) {
			name_what_blocks(&doors[i], near, beside);
		}
	}
	for (int i = 0; i < counts[3]; i++) {
		double before = solid_in(stock, counts[0], &rooms[i]), after = solid_in(ours, counts[1], &rooms[i]);
		int full = after >= MOST_LEFT;
		wrong |= full;
		printf("%s  nothing solid of the building is in room %d (square metres before: %.1f; now: %.2f)\n", full ? "FAIL" : "PASS", i + 1, before, after);
	}
	return wrong;
}
