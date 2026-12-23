// Finds what of a building's collision is in an interior's rooms or across its ways out, and where each piece can go instead.
// doorway_panels.py writes what this reads and reads what it writes.
//
// usage: clearrooms INPUT OUTPUT        exit status 1 with a line on stderr when something cannot be moved
//   INPUT: struct counts; the boxes of the rooms, the ways and what must stay clear; then for each geometry a struct geometry,
//   its corners as stored (3 int16 each) and its struct pieces. Metres, in the layout's coordinates.
//   OUTPUT: for each group that moves: the number of the geometry, the shift in steps, how many corners, and those.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REACH 0.1 // metres a stock piece may reach into a room, as its outer walls do
#define WAY_INSET 0.15 // metres of a way's box that a piece may reach into: its frame, floor and lintel
#define WAY_FOOT 0.4
#define WAY_HEAD 0.4
#define STEP_LIMIT 32767
#define TRIANGLE 0
#define MOST_POINTS 16 // of a triangle clipped by six planes

struct counts {
	int32_t rooms, ways, clear, geometries;
};

struct box {
	double low[3], high[3];
};

struct geometry {
	int32_t corners, pieces;
	double axes[3][3], origin[3], scale[3]; // where one step on each axis leads; metres of a step
};

struct piece {
	int32_t kind, count, corner[4], order; // 0: move it if it is in the way; 1: leave it; 2: move it
};

static struct counts counts;
static struct box *rooms, *ways, *clear;

static void *read_items(FILE *in, size_t count, size_t size) {
	void *items = malloc(count * size + 1);
	if (!items || fread(items, size, count, in) != count) {
		fprintf(stderr, "the input is too short\n");
		exit(2);
	}
	return items;
}

static void place(const struct geometry *g, const int stored[3], double out[3]) {
	for (int k = 0; k < 3; k++) {
		out[k] = g->origin[k] + stored[0] * g->axes[0][k] + stored[1] * g->axes[1][k] + stored[2] * g->axes[2][k];
	}
}

static struct box nothing(void) {
	return (struct box){{INFINITY, INFINITY, INFINITY}, {-INFINITY, -INFINITY, -INFINITY}};
}

static void grow(struct box *box, const double point[3]) {
	for (int k = 0; k < 3; k++) {
		box->low[k] = fmin(box->low[k], point[k]);
		box->high[k] = fmax(box->high[k], point[k]);
	}
}

static int reaches_into(const struct box *a, const struct box *b) {
	for (int k = 0; k < 3; k++) {
		if (fmin(a->high[k] - b->low[k], b->high[k] - a->low[k]) <= REACH) {
			return 0;
		}
	}
	return 1;
}

static int is_across(const struct box *piece, const struct box *way) {
	const double foot[3] = {WAY_INSET, WAY_INSET, WAY_FOOT}, head[3] = {WAY_INSET, WAY_INSET, WAY_HEAD};
	for (int k = 0; k < 3; k++) {
		if (piece->high[k] <= way->low[k] + foot[k] || piece->low[k] >= way->high[k] - head[k]) {
			return 0;
		}
	}
	return 1;
}

static int cuts_box(double points[MOST_POINTS][3], const struct box *room) {
	int count = 3;
	for (int plane = 0; plane < 6; plane++) {
		int axis = plane / 2, left = 0;
		double side = plane % 2 ? -1 : 1, limit = plane % 2 ? room->high[axis] - REACH : room->low[axis] + REACH, kept[MOST_POINTS][3];
		for (int i = 0; i < count; i++) {
			const double *a = points[i], *b = points[(i + 1) % count];
			double before = side * (a[axis] - limit), after = side * (b[axis] - limit);
			if (before >= 0) {
				memcpy(kept[left++], a, sizeof(kept[0]));
			}
			if (before * after < 0) {
				for (int k = 0; k < 3; k++) {
					kept[left][k] = a[k] + (b[k] - a[k]) * before / (before - after);
				}
				left++;
			}
		}
		if (!left) {
			return 0;
		}
		memcpy(points, kept, left * sizeof(kept[0]));
		count = left;
	}
	return 1;
}

static int is_in_the_way(const struct geometry *g, const int16_t *stored, const struct piece *piece, struct box *box) {
	double points[MOST_POINTS][3];
	*box = nothing();
	for (int i = 0; i < piece->count; i++) {
		const int16_t *at = stored + 3 * piece->corner[i];
		place(g, (int[3]){at[0], at[1], at[2]}, points[i]);
		grow(box, points[i]);
	}
	for (int r = 0; r < counts.rooms; r++) {
		double copy[MOST_POINTS][3];
		if (!reaches_into(box, &rooms[r])) {
			continue;
		}
		memcpy(copy, points, sizeof(copy));
		if (piece->kind != TRIANGLE || cuts_box(copy, &rooms[r])) {
			return 1;
		}
	}
	for (int w = 0; w < counts.ways; w++) {
		if (is_across(box, &ways[w])) {
			return 1;
		}
	}
	return 0;
}

struct shift {
	int step[3];
	double metres;
};

static int farthest_first(const void *a, const void *b) {
	double x = ((const struct shift *)a)->metres, y = ((const struct shift *)b)->metres;
	return (x < y) - (x > y);
}

// The farthest shift that the file can hold and that leaves the group's corners out of everything that must stay clear.
static int way_out(const struct geometry *g, const int16_t *stored, const int *group, int number, struct shift *found) {
	int low[3] = {STEP_LIMIT, STEP_LIMIT, STEP_LIMIT}, high[3] = {-STEP_LIMIT, -STEP_LIMIT, -STEP_LIMIT};
	struct shift shifts[6];
	for (int c = 0; c < g->corners; c++) {
		for (int k = 0; group[c] == number && k < 3; k++) {
			low[k] = stored[3 * c + k] < low[k] ? stored[3 * c + k] : low[k];
			high[k] = stored[3 * c + k] > high[k] ? stored[3 * c + k] : high[k];
		}
	}
	for (int i = 0; i < 6; i++) {
		int axis = i / 2, steps = i % 2 ? -STEP_LIMIT - low[axis] : STEP_LIMIT - high[axis];
		shifts[i] = (struct shift){{0, 0, 0}, fabs(steps * g->scale[axis])};
		shifts[i].step[axis] = steps;
	}
	qsort(shifts, 6, sizeof(*shifts), farthest_first);
	for (int i = 0; i < 6; i++) {
		struct box box = nothing();
		int hits = 0;
		for (int c = 0; c < g->corners; c++) {
			double at[3];
			if (group[c] != number) {
				continue;
			}
			place(g, (int[3]){stored[3 * c] + shifts[i].step[0], stored[3 * c + 1] + shifts[i].step[1], stored[3 * c + 2] + shifts[i].step[2]}, at);
			grow(&box, at);
		}
		for (int b = 0; b < counts.clear && !hits; b++) {
			hits = reaches_into(&box, &clear[b]);
		}
		if (!hits) {
			*found = shifts[i];
			return 1;
		}
	}
	return 0;
}

static void write_group(FILE *out, int geometry, const struct geometry *g, const int *group, int number, const struct shift *shift) {
	int count = 0;
	for (int c = 0; c < g->corners; c++) {
		count += group[c] == number;
	}
	fprintf(out, "%d %d %d %d %d", geometry, shift->step[0], shift->step[1], shift->step[2], count);
	for (int c = 0; c < g->corners; c++) {
		if (group[c] == number) {
			fprintf(out, " %d", c);
		}
	}
	fputc('\n', out);
}

static int root_of(int *parent, int c) {
	while (parent[c] != c) {
		c = parent[c] = parent[parent[c]];
	}
	return c;
}

// group: for each corner a number from 1 on, or 0 when it stays
static int move_geometry(FILE *out, int number, const struct geometry *g, const int16_t *stored, const struct piece *pieces) {
	char *moves = calloc(g->pieces + 1, 1);
	int *group = calloc(g->corners + 1, sizeof(*group)), *parent = malloc((g->corners + 1) * sizeof(*parent)), any = 0, wrong = 0;
	struct shift shift;
	if (!moves || !group || !parent) {
		exit(2);
	}
	for (int p = 0; p < g->pieces; p++) {
		struct box box;
		moves[p] = pieces[p].order == 2 || (!pieces[p].order && is_in_the_way(g, stored, &pieces[p], &box));
		any |= moves[p];
		for (int i = 0; moves[p] && i < pieces[p].count; i++) {
			group[pieces[p].corner[i]] = 1;
		}
	}
	for (int p = 0; any && p < g->pieces; p++) {
		for (int i = 0; !moves[p] && i < pieces[p].count; i++) {
			if (group[pieces[p].corner[i]]) {
				fprintf(stderr, "a piece of the wall shares a corner with one in the rooms or across a way out\n");
				wrong = 1;
				any = 0;
				break;
			}
		}
	}
	if (any && way_out(g, stored, group, 1, &shift)) {
		write_group(out, number, g, group, 1, &shift);
		any = 0;
	}
	for (int c = 0; c < g->corners; c++) {
		parent[c] = c;
	}
	for (int p = 0; any && p < g->pieces; p++) {
		for (int i = 1; moves[p] && i < pieces[p].count; i++) {
			parent[root_of(parent, pieces[p].corner[i])] = root_of(parent, pieces[p].corner[0]);
		}
	}
	for (int c = 0; any && c < g->corners; c++) {
		group[c] = group[c] ? root_of(parent, c) + 1 : 0;
	}
	for (int c = 0; any && c < g->corners; c++) {
		if (group[c] != c + 1) {
			continue;
		}
		if (way_out(g, stored, group, c + 1, &shift)) {
			write_group(out, number, g, group, c + 1, &shift);
			continue;
		}
		double at[3];
		place(g, (int[3]){stored[3 * c], stored[3 * c + 1], stored[3 * c + 2]}, at);
		fprintf(stderr, "a piece of the building with a corner at [%.1f, %.1f, %.1f] cannot be moved out of the rooms\n", at[0], at[1], at[2]);
		wrong = 1;
	}
	free(moves);
	free(group);
	free(parent);
	return wrong;
}

int main(int argc, char **argv) {
	FILE *in = argc == 3 ? fopen(argv[1], "rb") : NULL, *out = argc == 3 ? fopen(argv[2], "w") : NULL;
	int wrong = 0;
	if (!in || !out || fread(&counts, sizeof(counts), 1, in) != 1 || counts.rooms < 0 || counts.ways < 0 || counts.clear < 0 || counts.geometries < 0) {
		fprintf(stderr, "usage: %s INPUT OUTPUT\n", argv[0]);
		return 2;
	}
	rooms = read_items(in, counts.rooms, sizeof(*rooms));
	ways = read_items(in, counts.ways, sizeof(*ways));
	clear = read_items(in, counts.clear, sizeof(*clear));
	for (int number = 0; number < counts.geometries; number++) {
		struct geometry *g = read_items(in, 1, sizeof(*g));
		if (g->corners < 0 || g->pieces < 0) {
			return 2;
		}
		int16_t *stored = read_items(in, 3 * (size_t)g->corners, sizeof(*stored));
		struct piece *pieces = read_items(in, g->pieces, sizeof(*pieces));
		for (int p = 0; p < g->pieces; p++) {
			for (int i = 0; i < pieces[p].count; i++) {
				if (pieces[p].count > 4 || pieces[p].corner[i] < 0 || pieces[p].corner[i] >= g->corners) {
					fprintf(stderr, "a piece stands on a corner that is not there\n");
					return 2;
				}
			}
		}
		wrong |= move_geometry(out, number, g, stored, pieces);
		free(g);
		free(stored);
		free(pieces);
	}
	return fclose(out) || wrong;
}
