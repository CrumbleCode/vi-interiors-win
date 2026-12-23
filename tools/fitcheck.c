// Tells whether an interior fits its building and can be walked. fit_check.py says what is checked, and writes what this reads.
//
// usage: fitcheck INPUT SPOTS.json        exit status 1 when something is wrong
//   INPUT: struct counts, then the rooms, openings, building's triangles (9 floats each), models (a count and their triangles) and
//   items, as the structs here have them. Metres from the interior's origin and along its axes.
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CELL 0.05    // metres, as are all lengths here
#define SPACING 0.04 // between the points a triangle is taken as
#define BODY_LOW 0.25
#define BODY_HIGH 1.8
#define BODY_RADIUS 0.3 // what of a person can bump into things
#define WAY_DEEP 0.3    // that the walls between two rooms reach from the middle of their way
#define FROM_DOOR 0.6   // inside the opening, where the walk starts
#define NEAR_START 0.4  // from there to the first free place
#define MOST_CUT_OFF 0.5 // square metres of floor that may be out of reach, as behind a bed
#define MARGIN 0.05      // that the building may reach into the rooms
#define MOST_STICKING_IN 0.02 // square metres
#define DEEP 0.05             // that two things must share, each way, to be listed
#define LANDING 0.45          // from either end of stairs, where one stands
#define STEP_OFF 0.6          // how far to look for a place there
#define COVERING 0.08         // above the storey's floor
#define MOST_BARE 0.1         // square metres
#define CURB 0.03             // that a step may be too high unnoticed
#define GROUND_LOW (-0.12)
#define GROUND_HIGH 0.06 // round a storey's floor, in which there must be something to stand on
#define WALL_THICK 0.35  // a wall no higher than this lies flat: a floor
#define WINDOW_RAYS 12   // each way over a window
#define LOOK_OUT 0.5
#define LOOK_IN 0.8 // outside and inside a window
#define LEAST_CLEAR 0.4 // share of a window: bars take some of it
#define SPOTS 6
#define DIRECTIONS 16
#define EYE 1.6
#define MOST_LEVELS 8

enum { SWINGS = 1, WALL = 2, SHELL = 4, STAIRS = 8, UPRIGHT = 16 };
enum { SOUTH, NORTH, WEST, EAST };
static const char *const SIDE_NAMES[] = {"south", "north", "west", "east"};
static const double WAY_IN[][2] = {{0, 1}, {0, -1}, {1, 0}, {-1, 0}};

struct counts {
	int32_t rooms, openings, building, models, items;
};

struct box {
	double low[3], high[3];
};

struct opening {
	int32_t side, window, between, room, to, unused; // room and to: numbers from 0
	struct box box;
};

struct triangle {
	double corner[3][3];
};

struct item {
	int32_t model, kind;
	char name[64];
	double position[3], turn[4], size[3];
};

struct model {
	int32_t count;
	float *triangles;
};

struct placed {
	int first, count; // of its triangles among all
	struct box box;
};

struct flight {
	double top, bottom, head[2], foot[2];
};

struct grid {
	int wide, deep;
	double low[2];
	uint8_t *solid, *ground, *covered, *free, *seen;
};

static struct counts counts;
static struct box *rooms;
static struct opening *openings;
static struct item *items;
static struct placed *placed;
static struct triangle *triangles; // the building's first, then those of every item that does not swing
static int triangle_count;
static struct flight flights[MOST_LEVELS];
static int flight_count, problems;
static struct {
	char *text;
	size_t size;
} said; // problems are told last
static FILE *problem;

static void *read_items(FILE *in, size_t count, size_t size) {
	void *read = malloc(count * size + 1);
	if (!read || fread(read, size, count, in) != count) {
		fprintf(stderr, "the input is too short\n");
		exit(2);
	}
	return read;
}

static void rotate(const double q[4], const double v[3], double out[3]) {
	double t[3] = {2 * (q[1] * v[2] - q[2] * v[1]), 2 * (q[2] * v[0] - q[0] * v[2]), 2 * (q[0] * v[1] - q[1] * v[0])};
	out[0] = v[0] + q[3] * t[0] + q[1] * t[2] - q[2] * t[1];
	out[1] = v[1] + q[3] * t[1] + q[2] * t[0] - q[0] * t[2];
	out[2] = v[2] + q[3] * t[2] + q[0] * t[1] - q[1] * t[0];
}

static void grow(struct box *box, const double point[3]) {
	for (int k = 0; k < 3; k++) {
		box->low[k] = fmin(box->low[k], point[k]);
		box->high[k] = fmax(box->high[k], point[k]);
	}
}

static struct box nothing(void) {
	return (struct box){{INFINITY, INFINITY, INFINITY}, {-INFINITY, -INFINITY, -INFINITY}};
}

static void place_items(const struct model *models) {
	for (int i = 0; i < counts.items; i++) {
		const struct item *item = &items[i];
		const struct model *model = &models[item->model];
		placed[i] = (struct placed){triangle_count, 0, nothing()};
		if (item->kind & SWINGS) {
			continue;
		}
		placed[i].count = model->count;
		for (int k = 0; k < 3 * model->count; k++) {
			double sized[3], *point = triangles[triangle_count + k / 3].corner[k % 3];
			for (int axis = 0; axis < 3; axis++) {
				sized[axis] = model->triangles[3 * k + axis] * item->size[axis];
			}
			rotate(item->turn, sized, point);
			for (int axis = 0; axis < 3; axis++) {
				point[axis] += item->position[axis];
			}
			grow(&placed[i].box, point);
		}
		triangle_count += model->count;
	}
}

static void note_flight(int number) {
	const struct item *item = &items[number];
	double ahead[3], first = INFINITY, last = -INFINITY;
	if (flight_count == MOST_LEVELS - 1) {
		fprintf(stderr, "too many stairs\n");
		exit(2);
	}
	rotate(item->turn, (double[3]){1, 0, 0}, ahead);
	for (int k = 0; k < 3 * placed[number].count; k++) {
		const double *point = triangles[placed[number].first + k / 3].corner[k % 3];
		double along = (point[0] - item->position[0]) * ahead[0] + (point[1] - item->position[1]) * ahead[1] + (point[2] - item->position[2]) * ahead[2];
		first = fmin(first, along);
		last = fmax(last, along);
	}
	struct flight *flight = &flights[flight_count++];
	flight->top = item->position[2];
	flight->bottom = placed[number].box.low[2];
	for (int k = 0; k < 2; k++) {
		flight->head[k] = item->position[k] + ahead[k] * (last + LANDING);
		flight->foot[k] = item->position[k] + ahead[k] * (first - LANDING);
	}
}

// ---- points all over a triangle, in rows along its longest side, and the area each stands for

typedef void (*use_point)(void *to, const double point[3], double area);

static int steps(double length) {
	return (int)ceil(pow(2, ceil(2 * log2(fmax(length / SPACING, 1))) / 2));
}

static double apart(const double a[3], const double b[3]) {
	return sqrt((a[0] - b[0]) * (a[0] - b[0]) + (a[1] - b[1]) * (a[1] - b[1]) + (a[2] - b[2]) * (a[2] - b[2]));
}

static void sample(const struct triangle *t, use_point use, void *to) {
	int longest = 0;
	double length = 0;
	for (int k = 0; k < 3; k++) {
		double side = apart(t->corner[k], t->corner[(k + 1) % 3]);
		if (side > length) {
			length = side;
			longest = k;
		}
	}
	const double *a = t->corner[longest], *b = t->corner[(longest + 1) % 3], *c = t->corner[(longest + 2) % 3];
	double x = apart(a, c), y = apart(b, c), half = (length + x + y) / 2;
	double area = sqrt(fmax(half * (half - length) * (half - x) * (half - y), 0));
	int along = steps(length), up = steps(2 * area / fmax(length, 1e-9));
	double whole = (along + 1) * (up + 1) / 2.0; // the sum of what is left of a row's length, over all points
	for (int row = 0; row <= up; row++) {
		double t_up = (double)row / up;
		for (int i = 0; i <= along; i++) {
			double u = (double)i / along, point[3];
			for (int k = 0; k < 3; k++) {
				point[k] = a[k] * (1 - u) * (1 - t_up) + b[k] * u * (1 - t_up) + c[k] * t_up;
			}
			use(to, point, area * (1 - t_up) / whole);
		}
	}
}

// ---- the building in the rooms

struct inside {
	const struct box *room;
	struct box found;
	double area;
};

static void add_inside(void *to, const double point[3], double area) {
	struct inside *in = to;
	for (int k = 0; k < 3; k++) {
		if (point[k] <= in->room->low[k] + MARGIN || point[k] >= in->room->high[k] - MARGIN) {
			return;
		}
	}
	grow(&in->found, point);
	in->area += area;
}

static int apart_boxes(const struct triangle *t, const struct box *box, double more) {
	for (int k = 0; k < 3; k++) {
		double a = t->corner[0][k], b = t->corner[1][k], c = t->corner[2][k];
		if (fmax(a, fmax(b, c)) <= box->low[k] - more || fmin(a, fmin(b, c)) >= box->high[k] + more) {
			return 1;
		}
	}
	return 0;
}

static void check_building(void) {
	for (int r = 0; r < counts.rooms; r++) {
		struct inside in = {&rooms[r], nothing(), 0};
		for (int i = 0; i < counts.building; i++) {
			if (!apart_boxes(&triangles[i], &rooms[r], 0)) {
				sample(&triangles[i], add_inside, &in);
			}
		}
		if (in.area > MOST_STICKING_IN) {
			problems++;
			fprintf(problem, "PROBLEM  %.2f square metres of the building are in the room, from [%.2f, %.2f, %.2f] to [%.2f, %.2f, %.2f]\n", in.area,
			        in.found.low[0], in.found.low[1], in.found.low[2], in.found.high[0], in.found.high[1], in.found.high[2]);
		}
	}
}

// ---- furniture in walls and in each other

static int is_furniture(int i) {
	return !(items[i].kind & (SWINGS | STAIRS | SHELL));
}

static int is_standing_wall(int i) {
	return !(items[i].kind & (SWINGS | STAIRS)) && items[i].kind & WALL && items[i].kind & UPRIGHT &&
	       placed[i].box.high[2] - placed[i].box.low[2] > WALL_THICK;
}

// How far two boxes are in each other, the shortest way; below 0 when they are apart.
static double depth(const struct box *a, const struct box *b) {
	double least = INFINITY;
	for (int k = 0; k < 3; k++) {
		least = fmin(least, fmin(a->high[k], b->high[k]) - fmax(a->low[k], b->low[k]));
	}
	return least;
}

static void check_furniture(void) {
	for (int i = 0; i < counts.items; i++) {
		double deepest = 0;
		if (!is_furniture(i)) {
			continue;
		}
		for (int k = 0; k < counts.items; k++) {
			deepest = is_standing_wall(k) ? fmax(deepest, depth(&placed[i].box, &placed[k].box)) : deepest;
		}
		if (deepest > DEEP) {
			problems++;
			fprintf(problem, "PROBLEM  %d %s is %.2f metres in a wall\n", i + 1, items[i].name, deepest);
		}
	}
}

static void list_shared(void) {
	for (int i = 0; i < counts.items; i++) {
		for (int k = i + 1; k < counts.items && is_furniture(i); k++) {
			if (is_furniture(k) && depth(&placed[i].box, &placed[k].box) > DEEP) {
				printf("LOOK     %d %s and %d %s are in the same place\n", i + 1, items[i].name, k + 1, items[k].name);
			}
		}
	}
}

static void check_walls_below(void) {
	for (int f = 0; f < flight_count; f++) {
		double level = flights[f].top;
		for (int i = 0; i < counts.items; i++) {
			const struct box *box = &placed[i].box;
			double through = box->high[2] - level;
			if (is_standing_wall(i) && box->low[2] < level - WALL_THICK && through > CURB && through < BODY_LOW) {
				problems++;
				fprintf(problem, "PROBLEM  a wall of the storey below comes %.2f metres through the floor, from [%.2f, %.2f] to [%.2f, %.2f]\n", through,
				        box->low[0], box->low[1], box->high[0], box->high[1]);
			}
		}
	}
}

// ---- windows

static int crossed(const struct triangle *t, const double start[3], const double way[3]) {
	const double *a = t->corner[0], *b = t->corner[1], *c = t->corner[2];
	double e1[3] = {b[0] - a[0], b[1] - a[1], b[2] - a[2]}, e2[3] = {c[0] - a[0], c[1] - a[1], c[2] - a[2]};
	double p[3] = {way[1] * e2[2] - way[2] * e2[1], way[2] * e2[0] - way[0] * e2[2], way[0] * e2[1] - way[1] * e2[0]};
	double size = e1[0] * p[0] + e1[1] * p[1] + e1[2] * p[2];
	if (fabs(size) < 1e-12) {
		return 0;
	}
	double s[3] = {start[0] - a[0], start[1] - a[1], start[2] - a[2]};
	double q[3] = {s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0]};
	double u = (s[0] * p[0] + s[1] * p[1] + s[2] * p[2]) / size, v = (way[0] * q[0] + way[1] * q[1] + way[2] * q[2]) / size;
	double at = (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) / size;
	return u >= 0 && v >= 0 && u + v <= 1 && at >= 0 && at <= 1;
}

// The share of a window that one can see through from inside, between the building, the walls and the furniture.
static double seen_through(const struct opening *window, struct triangle *near) {
	int axis = window->side == WEST || window->side == EAST ? 0 : 1, count = 0, clear = 0;
	double way[3] = {WAY_IN[window->side][0] * (LOOK_OUT + LOOK_IN), WAY_IN[window->side][1] * (LOOK_OUT + LOOK_IN), 0};
	for (int i = 0; i < triangle_count; i++) {
		if (!apart_boxes(&triangles[i], &window->box, LOOK_IN)) {
			near[count++] = triangles[i];
		}
	}
	for (int ray = 0; ray < WINDOW_RAYS * WINDOW_RAYS; ray++) {
		double across = (ray / WINDOW_RAYS + 0.5) / WINDOW_RAYS, up = (ray % WINDOW_RAYS + 0.5) / WINDOW_RAYS, start[3];
		int hit = 0;
		for (int k = 0; k < 3; k++) {
			start[k] = window->box.low[k] + (window->box.high[k] - window->box.low[k]) * (k == 2 ? up : across);
		}
		start[axis] = window->box.low[axis];
		start[0] -= WAY_IN[window->side][0] * LOOK_OUT;
		start[1] -= WAY_IN[window->side][1] * LOOK_OUT;
		for (int i = 0; i < count && !hit; i++) {
			hit = crossed(&near[i], start, way);
		}
		clear += !hit;
	}
	return (double)clear / (WINDOW_RAYS * WINDOW_RAYS);
}

static void check_windows(void) {
	struct triangle *near = malloc((triangle_count + 1) * sizeof(*near));
	int count = 0;
	for (int i = 0; near && i < counts.openings; i++) {
		if (!openings[i].window) {
			continue;
		}
		count++;
		double share = seen_through(&openings[i], near);
		if (share < LEAST_CLEAR) {
			problems++;
			fprintf(problem, "PROBLEM  only %.0f %% of the window on the %s side at [%.1f, %.1f, %.1f] can be seen through\n", 100 * share,
			        SIDE_NAMES[openings[i].side], openings[i].box.low[0], openings[i].box.low[1], openings[i].box.low[2]);
		}
	}
	free(near);
	if (count) {
		printf("%d windows\n", count);
	}
}

// ---- walking

static struct grid new_grid(void) {
	struct grid grid = {0};
	struct box hull = nothing();
	for (int r = 0; r < counts.rooms; r++) {
		grow(&hull, rooms[r].low);
		grow(&hull, rooms[r].high);
	}
	grid.low[0] = hull.low[0];
	grid.low[1] = hull.low[1];
	grid.wide = (int)ceil((hull.high[0] - hull.low[0]) / CELL);
	grid.deep = (int)ceil((hull.high[1] - hull.low[1]) / CELL);
	size_t cells = (size_t)grid.wide * grid.deep;
	uint8_t **all[] = {&grid.solid, &grid.ground, &grid.covered, &grid.free, &grid.seen};
	for (int i = 0; i < 5; i++) {
		*all[i] = calloc(cells + 1, 1);
		if (!*all[i]) {
			exit(2);
		}
	}
	return grid;
}

static void delete_grid(struct grid *grid) {
	free(grid->solid);
	free(grid->ground);
	free(grid->covered);
	free(grid->free);
	free(grid->seen);
}

static int cell_at(const struct grid *grid, double x, double y) {
	double column = floor((x - grid->low[0]) / CELL), row = floor((y - grid->low[1]) / CELL);
	return column < 0 || row < 0 || column >= grid->wide || row >= grid->deep ? -1 : (int)column * grid->deep + (int)row;
}

static void middle_of(const struct grid *grid, int cell, double middle[2]) {
	middle[0] = grid->low[0] + (cell / grid->deep + 0.5) * CELL;
	middle[1] = grid->low[1] + (cell % grid->deep + 0.5) * CELL;
}

struct marking {
	struct grid *grid;
	double level;
	int covers;
};

// Marks a cell and those round it: a cell between two points counts too.
static void mark_round(const struct grid *grid, uint8_t *marks, const double point[3]) {
	int column = (int)floor((point[0] - grid->low[0]) / CELL), row = (int)floor((point[1] - grid->low[1]) / CELL);
	if (column < 0 || row < 0 || column >= grid->wide || row >= grid->deep) {
		return;
	}
	for (int x = column - 1; x <= column + 1; x++) {
		for (int y = row - 1; y <= row + 1; y++) {
			if (x >= 0 && y >= 0 && x < grid->wide && y < grid->deep) {
				marks[x * grid->deep + y] = 1;
			}
		}
	}
}

static void mark(void *to, const double point[3], double area) {
	(void)area;
	struct marking *marking = to;
	struct grid *grid = marking->grid;
	double height = point[2] - marking->level;
	int cell = height > BODY_LOW && height < BODY_HIGH ? cell_at(grid, point[0], point[1]) : -1;
	if (cell >= 0) {
		grid->solid[cell] = 1;
	}
	if (height > GROUND_LOW && height < GROUND_HIGH) {
		mark_round(grid, grid->ground, point);
	}
	if (marking->covers && fabs(height) < COVERING) {
		mark_round(grid, grid->covered, point);
	}
}

static int is_in_a_room(const double middle[2]) {
	for (int r = 0; r < counts.rooms; r++) {
		if (middle[0] >= rooms[r].low[0] && middle[0] <= rooms[r].high[0] && middle[1] >= rooms[r].low[1] && middle[1] <= rooms[r].high[1]) {
			return 1;
		}
	}
	for (int i = 0; i < counts.openings; i++) {
		const struct box *box = &openings[i].box;
		if (openings[i].between && middle[0] >= box->low[0] - WAY_DEEP && middle[0] <= box->high[0] + WAY_DEEP && middle[1] >= box->low[1] - WAY_DEEP &&
		    middle[1] <= box->high[1] + WAY_DEEP) {
			return 1;
		}
	}
	return 0;
}

static void find_free(struct grid *grid) {
	int reach = (int)(BODY_RADIUS / CELL);
	for (int cell = 0; cell < grid->wide * grid->deep; cell++) {
		int column = cell / grid->deep, row = cell % grid->deep, fits = 1;
		for (int x = -reach; x <= reach && fits; x++) {
			for (int y = -reach; y <= reach && fits; y++) {
				if (hypot(x, y) * CELL > BODY_RADIUS) {
					continue;
				}
				int a = column + x, b = row + y;
				fits = a >= 0 && b >= 0 && a < grid->wide && b < grid->deep && !grid->solid[a * grid->deep + b];
			}
		}
		grid->free[cell] = fits;
	}
}

static int nearest(const struct grid *grid, const uint8_t *among, const double place[2], double reach) {
	int found = -1;
	double least = reach;
	for (int cell = 0; cell < grid->wide * grid->deep; cell++) {
		double middle[2];
		if (!among[cell]) {
			continue;
		}
		middle_of(grid, cell, middle);
		double away = hypot(middle[0] - place[0], middle[1] - place[1]);
		if (away <= least && (found < 0 || away < least)) {
			found = cell;
			least = away;
		}
	}
	return found;
}

// Marks with a number the free cells one can walk to from a start; gives how many, with the sums of their middles.
static int flood(const struct grid *grid, uint8_t *seen, int start, uint8_t number, int *waiting, double sums[2]) {
	int count = 0, left = 1;
	waiting[0] = start;
	seen[start] = number;
	sums[0] = sums[1] = 0;
	while (left) {
		int cell = waiting[--left], column = cell / grid->deep, row = cell % grid->deep;
		double middle[2];
		middle_of(grid, cell, middle);
		sums[0] += middle[0];
		sums[1] += middle[1];
		count++;
		const int beside[4] = {column + 1 < grid->wide ? cell + grid->deep : -1, column ? cell - grid->deep : -1, row + 1 < grid->deep ? cell + 1 : -1, row ? cell - 1 : -1};
		for (int k = 0; k < 4; k++) {
			if (beside[k] >= 0 && grid->free[beside[k]] && !seen[beside[k]]) {
				seen[beside[k]] = number;
				waiting[left++] = beside[k];
			}
		}
	}
	return count;
}

// The first of the rooms that are joined to one.
static int group_of(int room) {
	for (int changed = 1; changed;) {
		changed = 0;
		for (int i = 0; i < counts.openings; i++) {
			int a = openings[i].room, b = openings[i].to;
			if (openings[i].between && (a == room || b == room) && (a < room || b < room)) {
				room = a < b ? a : b;
				changed = 1;
			}
		}
	}
	return room;
}

static void inside_door(const struct opening *opening, double place[2]) {
	for (int k = 0; k < 2; k++) {
		place[k] = (opening->box.low[k] + opening->box.high[k]) / 2 + WAY_IN[opening->side][k] * FROM_DOOR;
	}
}

// Walks in through the first door of each group of rooms, and looks whether its other doors can be reached.
static void walk_from_doors(struct grid *grid, const char *name, int *waiting) {
	uint8_t *own = malloc((size_t)grid->wide * grid->deep + 1);
	int number = 0;
	for (int i = 0; own && i < counts.openings; i++) {
		double place[2], sums[2];
		int first = 1, other = 0;
		if (openings[i].window || openings[i].between) {
			continue;
		}
		number++;
		for (int k = 0; k < i; k++) {
			first &= openings[k].window || openings[k].between || group_of(openings[k].room) != group_of(openings[i].room);
		}
		if (!first) {
			continue;
		}
		inside_door(&openings[i], place);
		int start = nearest(grid, grid->free, place, NEAR_START);
		if (start < 0) {
			problems++;
			fprintf(problem, "PROBLEM  nobody can get %s: the way in is blocked, nobody fits just inside the outer door", name);
			fprintf(problem, number > 1 ? " %d\n" : "\n", number);
			continue;
		}
		memset(own, 0, (size_t)grid->wide * grid->deep);
		flood(grid, own, start, 1, waiting, sums);
		other = number;
		for (int k = i + 1; k < counts.openings; k++) {
			if (openings[k].window || openings[k].between) {
				continue;
			}
			other++;
			inside_door(&openings[k], place);
			if (group_of(openings[k].room) == group_of(openings[i].room) && nearest(grid, own, place, NEAR_START) < 0) {
				problems++;
				fprintf(problem, "PROBLEM  one cannot walk to outer door %d\n", other);
			}
		}
		for (int cell = 0; cell < grid->wide * grid->deep; cell++) {
			grid->seen[cell] |= own[cell];
		}
	}
	free(own);
}

static void check_cut_off(struct grid *grid, const char *name, int *waiting) {
	uint8_t *left = malloc((size_t)grid->wide * grid->deep + 1);
	if (!left) {
		return;
	}
	memcpy(left, grid->seen, (size_t)grid->wide * grid->deep);
	for (int cell = 0; cell < grid->wide * grid->deep; cell++) {
		double sums[2];
		if (!grid->free[cell] || left[cell]) {
			continue;
		}
		int count = flood(grid, left, cell, 1, waiting, sums);
		if (count * CELL * CELL > MOST_CUT_OFF) {
			problems++;
			fprintf(problem, "PROBLEM  %.1f square metres round [%.1f, %.1f] %s cannot be reached\n", count * CELL * CELL, sums[0] / count, sums[1] / count, name);
		}
	}
	free(left);
}

static void look_for_bare_floor(const struct grid *grid, const char *name) {
	double sums[2] = {0, 0}, middle[2];
	int bare = 0;
	for (int cell = 0; cell < grid->wide * grid->deep; cell++) {
		if (!grid->seen[cell] || grid->covered[cell]) {
			continue;
		}
		middle_of(grid, cell, middle);
		sums[0] += middle[0];
		sums[1] += middle[1];
		bare++;
	}
	if (bare * CELL * CELL > MOST_BARE) {
		printf("LOOK     %.1f square metres of floor %s have no covering, round [%.1f, %.1f]\n", bare * CELL * CELL, name, sums[0] / bare, sums[1] / bare);
	}
}

static int clear_steps(const struct grid *grid, int cell, double x_way, double y_way) {
	int longest = grid->wide + grid->deep;
	for (int step = 0; step < longest; step++) {
		int x = (int)(cell / grid->deep + x_way * step), y = (int)(cell % grid->deep + y_way * step);
		if (x < 0 || y < 0 || x >= grid->wide || y >= grid->deep || grid->solid[x * grid->deep + y]) {
			return step;
		}
	}
	return longest;
}

// Places far from each other, each looking the longest way.
static void write_spots(const struct grid *grid, double level, FILE *spots, int *written) {
	int cells = grid->wide * grid->deep, wanted = counts.rooms > SPOTS ? counts.rooms : SPOTS, at = -1;
	double *away = malloc((cells + 1) * sizeof(*away)), least = INFINITY;
	for (int cell = 0; away && cell < cells; cell++) {
		double corner = cell / grid->deep + cell % grid->deep;
		away[cell] = grid->seen[cell] ? INFINITY : -1;
		if (grid->seen[cell] && corner < least) {
			least = corner;
			at = cell;
		}
	}
	for (int spot = 0; spot < wanted && at >= 0; spot++) {
		double middle[2], best_way[2] = {1, 0}, farthest = 0;
		int best = -1, next = -1;
		for (int k = 0; k < DIRECTIONS; k++) {
			double turn = k * 2 * M_PI / DIRECTIONS;
			int clear = clear_steps(grid, at, cos(turn), sin(turn));
			if (clear > best) {
				best = clear;
				best_way[0] = cos(turn);
				best_way[1] = sin(turn);
			}
		}
		middle_of(grid, at, middle);
		fprintf(spots, "%s[[%.2f, %.2f, %.2f], [%.3f, %.3f]]", (*written)++ ? ", " : "", middle[0], middle[1], EYE + level, best_way[0], best_way[1]);
		for (int cell = 0; cell < cells; cell++) {
			if (away[cell] < 0) {
				continue;
			}
			away[cell] = fmin(away[cell], hypot(cell / grid->deep - at / grid->deep, cell % grid->deep - at % grid->deep));
			if (away[cell] > farthest) {
				farthest = away[cell];
				next = cell;
			}
		}
		at = next;
	}
	free(away);
}

static int rising(const void *a, const void *b) {
	double x = *(const double *)a, y = *(const double *)b;
	return (x > y) - (x < y);
}

// Marks what is in the way, on the ground and over it, on one storey.
static void look_at_storey(struct grid *grid, double level) {
	for (int i = 0; i < counts.items; i++) {
		struct marking marking = {grid, level, !(items[i].kind & WALL)};
		if (placed[i].box.high[2] < level + GROUND_LOW || placed[i].box.low[2] > level + BODY_HIGH) {
			continue;
		}
		for (int k = 0; k < placed[i].count; k++) {
			sample(&triangles[placed[i].first + k], mark, &marking);
		}
	}
	for (int cell = 0; cell < grid->wide * grid->deep; cell++) {
		double middle[2];
		middle_of(grid, cell, middle);
		grid->solid[cell] |= !is_in_a_room(middle) || (level > 0 && !grid->ground[cell]);
	}
	find_free(grid);
}

static void walk(FILE *spots) {
	double levels[MOST_LEVELS] = {0};
	int level_count = 1, written = 0, is_begun[MOST_LEVELS] = {1};
	const double *begins[MOST_LEVELS] = {0};
	double total = 0, reachable = 0;
	for (int f = 0; f < flight_count; f++) {
		int known = 0;
		for (int k = 0; k < level_count; k++) {
			known |= levels[k] == flights[f].top;
		}
		if (!known) {
			levels[level_count++] = flights[f].top;
		}
	}
	qsort(levels, level_count, sizeof(*levels), rising);
	fprintf(spots, "{\"levels\": [");
	for (int k = 0; k < level_count; k++) {
		fprintf(spots, "%s%g", k ? ", " : "", levels[k]);
	}
	fprintf(spots, "], \"spots\": [");
	for (int number = 0; number < level_count; number++) {
		struct grid grid = new_grid();
		int *waiting = malloc(((size_t)grid.wide * grid.deep + 1) * sizeof(*waiting));
		char name[32];
		double sums[2];
		snprintf(name, sizeof(name), level_count > 1 ? "on storey %d" : "in it", number);
		look_at_storey(&grid, levels[number]);
		if (!waiting) {
			exit(2);
		}
		if (!number) {
			walk_from_doors(&grid, name, waiting);
		}
		int start = number && is_begun[number] ? nearest(&grid, grid.free, begins[number], STEP_OFF) : -1;
		if (start >= 0) {
			flood(&grid, grid.seen, start, 1, waiting, sums);
		}
		int seen = 0;
		for (int cell = 0; cell < grid.wide * grid.deep; cell++) {
			total += grid.free[cell];
			seen += grid.seen[cell];
		}
		reachable += seen;
		if (number && !seen) {
			problems++;
			fprintf(problem, "PROBLEM  nobody can get %s: the stairs to it end at a wall or a thing, or cannot be reached\n", name);
		}
		for (int f = 0; seen && f < flight_count; f++) {
			for (int k = number + 1; k < level_count; k++) {
				if (flights[f].top == levels[k] && fabs(flights[f].bottom - levels[number]) < BODY_LOW && nearest(&grid, grid.seen, flights[f].foot, STEP_OFF) >= 0) {
					is_begun[k] = 1;
					begins[k] = flights[f].head;
				}
			}
		}
		if (seen) {
			check_cut_off(&grid, name, waiting);
			look_for_bare_floor(&grid, name);
			write_spots(&grid, levels[number], spots, &written);
		}
		free(waiting);
		delete_grid(&grid);
	}
	fprintf(spots, "]}\n");
	printf("%.1f square metres to walk on, %.1f of them from the door\n", total * CELL * CELL, reachable * CELL * CELL);
}

static void read_input(FILE *in) {
	if (fread(&counts, sizeof(counts), 1, in) != 1 || counts.rooms < 1 || counts.openings < 0 || counts.building < 0 || counts.models < 0 || counts.items < 0) {
		fprintf(stderr, "that is no input for this\n");
		exit(2);
	}
	rooms = read_items(in, counts.rooms, sizeof(*rooms));
	openings = read_items(in, counts.openings, sizeof(*openings));
	float *building = read_items(in, counts.building, 9 * sizeof(*building));
	struct model *models = calloc(counts.models + 1, sizeof(*models));
	for (int i = 0; models && i < counts.models; i++) {
		int32_t *count = read_items(in, 1, sizeof(*count));
		models[i] = (struct model){*count, read_items(in, *count, 9 * sizeof(float))};
		free(count);
	}
	items = read_items(in, counts.items, sizeof(*items));
	placed = calloc(counts.items + 1, sizeof(*placed));
	size_t most = counts.building;
	for (int i = 0; i < counts.items; i++) {
		if (items[i].model < 0 || items[i].model >= counts.models) {
			exit(2);
		}
		items[i].name[sizeof(items[i].name) - 1] = 0;
		most += models[items[i].model].count;
	}
	triangles = malloc((most + 1) * sizeof(*triangles));
	if (!placed || !triangles) {
		exit(2);
	}
	for (int i = 0; i < 9 * counts.building; i++) {
		triangles[i / 9].corner[i / 3 % 3][i % 3] = building[i];
	}
	triangle_count = counts.building;
	place_items(models);
	for (int i = 0; i < counts.items; i++) {
		if (items[i].kind & STAIRS) {
			note_flight(i);
		}
	}
}

int main(int argc, char **argv) {
	FILE *in = argc == 3 ? fopen(argv[1], "rb") : NULL, *spots = argc == 3 ? fopen(argv[2], "w") : NULL;
	problem = open_memstream(&said.text, &said.size);
	if (!in || !spots || !problem) {
		fprintf(stderr, "usage: %s INPUT SPOTS.json\n", argv[0]);
		return 2;
	}
	read_input(in);
	fclose(in);
	check_furniture();
	check_building();
	check_walls_below();
	check_windows();
	walk(spots);
	list_shared();
	fclose(spots);
	fclose(problem);
	fputs(said.text, stdout);
	return problems > 0;
}
