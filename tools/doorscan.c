// Measures the clear space on both sides of map doors against the map's collision, to find buildings fit for an interior.
//
// usage: doorscan ARCHIVE.rpf TABLE_DIR PLACEMENTS.tsv DOORS.tsv > SPOTS.tsv
//   PLACEMENTS.tsv: from mapdump
//   DOORS.tsv: name, kind, x, y, z of the sill's middle, nx, ny of the door plane's normal, then anything
// Prints each door's line and, for the side of the normal and then the other, in metres: nearest and median hit of nine
// rays through the doorway, the roof 1 m and 2.5 m out, the walls to the left and right, and the floor below.
#include <dirent.h>
#include <fcntl.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include "rpf9_decode.h"
#include "rpf9_table.h"

#define VERSION_AT 16 // byte of a resource location record
#define COLLISION_VERSION 6
#define NAME_COLUMN 0x73BCB72DCE74F11Full
#define BOX_COLUMN 0x354D34A2F99040D1ull // six floats: the collision's box
#define MAX_DECODED (64u << 20)
#define SYSTEM_BASE 0x50000000u

// Bounds, as in the toolset's rpf9_bounds.py.
#define KIND_AT 0x10
#define COMPOSITE 6
#define GEOMETRY 5
#define COMPOSITE_BYTES 0x9A
#define GEOMETRY_BYTES 0xD8
#define CHILDREN_AT 0x70
#define TRANSFORMS_AT 0x78
#define CHILD_COUNT_AT 0x98
#define PRIMITIVES_AT 0x88
#define SCALE_AT 0x90
#define OFFSET_AT 0xA0
#define VERTICES_AT 0xB0
#define VERTEX_COUNT_AT 0xD0
#define PRIMITIVE_COUNT_AT 0xD4
#define PRIMITIVE_BYTES 16
#define TRIANGLE 0
#define BOX 3
#define MAX_DEPTH 8

#define REACH 14.0f       // metres looked at round a door
#define MODEL_EXTENT 60.0f // a box all within this of the origin is a model's own, not in world coordinates
#define EYE 1.1f          // metres above the sill

typedef struct {
	float x, y, z;
} vec;

typedef struct {
	float m[4][3]; // row vectors: three axes, then the translation
} transform;

struct bytes {
	const uint8_t *data;
	size_t size;
};

struct collision {
	uint64_t name, at;
	uint32_t stored, system, decoded;
	vec low, high;
};

struct placement {
	const struct collision *collision;
	transform to_world;
};

struct triangles {
	vec (*corners)[3];
	size_t count, room;
	vec centre; // only those within REACH of it are kept
};

static struct collision *collisions;
static struct placement *placements;
static size_t collision_count, placement_count;

static vec add(vec a, vec b) { return (vec){a.x + b.x, a.y + b.y, a.z + b.z}; }
static vec sub(vec a, vec b) { return (vec){a.x - b.x, a.y - b.y, a.z - b.z}; }
static vec times(vec a, float k) { return (vec){a.x * k, a.y * k, a.z * k}; }
static float dot(vec a, vec b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static vec cross(vec a, vec b) { return (vec){a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static vec vec_at(const uint8_t *p) { vec v; memcpy(&v, p, sizeof(v)); return v; }

static vec apply(const transform *t, vec v) {
	return (vec){v.x * t->m[0][0] + v.y * t->m[1][0] + v.z * t->m[2][0] + t->m[3][0],
	             v.x * t->m[0][1] + v.y * t->m[1][1] + v.z * t->m[2][1] + t->m[3][1],
	             v.x * t->m[0][2] + v.y * t->m[1][2] + v.z * t->m[2][2] + t->m[3][2]};
}

static int apart(float a, float b, float c, float centre) {
	return fminf(a, fminf(b, c)) > centre + REACH || fmaxf(a, fmaxf(b, c)) < centre - REACH;
}

static void add_triangle(struct triangles *out, vec a, vec b, vec c) {
	if (apart(a.x, b.x, c.x, out->centre.x) || apart(a.y, b.y, c.y, out->centre.y) || apart(a.z, b.z, c.z, out->centre.z)) {
		return;
	}
	if (out->count == out->room) {
		out->room = out->room ? 2 * out->room : 4096;
		out->corners = realloc(out->corners, out->room * sizeof(*out->corners));
		if (!out->corners) {
			perror("realloc");
			exit(1);
		}
	}
	vec *corners = out->corners[out->count++];
	corners[0] = a, corners[1] = b, corners[2] = c;
}

// The size bytes at the address stored at offset at, or NULL when they are not all in the file.
static const uint8_t *target(struct bytes file, const uint8_t *at, uint64_t size) {
	uint64_t pos = rd64(at) - SYSTEM_BASE;
	return pos <= file.size && size <= file.size - pos ? file.data + pos : NULL;
}

// Four alternating corners give a box; its faces as triangles.
static void add_box(struct triangles *out, const vec c[4]) {
	static const uint8_t faces[12][3] = {{0, 2, 1}, {1, 2, 3}, {4, 5, 6}, {5, 7, 6}, {0, 1, 4}, {1, 5, 4},
	                                     {2, 6, 3}, {3, 6, 7}, {0, 4, 2}, {2, 4, 6}, {1, 3, 5}, {3, 7, 5}};
	vec middle = times(add(add(c[0], c[1]), add(c[2], c[3])), 0.25f), corners[8];
	vec edges[3] = {times(sub(add(c[1], c[3]), add(c[0], c[2])), 0.25f), times(sub(add(c[2], c[3]), add(c[0], c[1])), 0.25f),
	                times(sub(add(c[1], c[2]), add(c[0], c[3])), 0.25f)};
	for (int i = 0; i < 8; i++) {
		corners[i] = middle;
		for (int k = 0; k < 3; k++) {
			corners[i] = add(corners[i], times(edges[k], i >> k & 1 ? 1 : -1));
		}
	}
	for (int i = 0; i < 12; i++) {
		add_triangle(out, corners[faces[i][0]], corners[faces[i][1]], corners[faces[i][2]]);
	}
}

static void add_geometry(struct triangles *out, struct bytes file, const uint8_t *bound, const transform *to_world) {
	uint32_t vertex_count = rd32(bound + VERTEX_COUNT_AT), primitive_count = rd32(bound + PRIMITIVE_COUNT_AT);
	const uint8_t *vertices = target(file, bound + VERTICES_AT, 6ull * vertex_count);
	const uint8_t *primitives = target(file, bound + PRIMITIVES_AT, (uint64_t)PRIMITIVE_BYTES * primitive_count);
	if (!vertices || !primitives) {
		return;
	}
	vec scale = vec_at(bound + SCALE_AT), offset = vec_at(bound + OFFSET_AT);
	for (uint32_t i = 0; i < primitive_count; i++) {
		const uint8_t *primitive = primitives + PRIMITIVE_BYTES * i;
		int kind = primitive[3] & 7, corner_count = kind == BOX ? 4 : 3;
		if (kind != BOX && kind != TRIANGLE) {
			continue;
		}
		vec corners[4];
		int good = 1;
		for (int k = 0; k < corner_count; k++) {
			uint32_t index = t_rd16(primitive + 4 + 2 * k) & 0x7FFF;
			if (index >= vertex_count) {
				good = 0;
				break;
			}
			int16_t steps[3];
			memcpy(steps, vertices + 6 * index, sizeof(steps));
			corners[k] = apply(to_world, (vec){offset.x + steps[0] * scale.x, offset.y + steps[1] * scale.y, offset.z + steps[2] * scale.z});
		}
		if (!good) {
			continue;
		}
		if (kind == BOX) {
			add_box(out, corners);
			continue;
		}
		add_triangle(out, corners[0], corners[1], corners[2]);
	}
}

static void add_bound(struct triangles *out, struct bytes file, const uint8_t *bound, const transform *to_world, int depth) {
	size_t left = file.data + file.size - bound;
	if (depth > MAX_DEPTH || left < COMPOSITE_BYTES) {
		return;
	}
	if (bound[KIND_AT] == GEOMETRY && left >= GEOMETRY_BYTES) {
		add_geometry(out, file, bound, to_world);
		return;
	}
	uint32_t count = t_rd16(bound + CHILD_COUNT_AT);
	if (bound[KIND_AT] != COMPOSITE) {
		return;
	}
	const uint8_t *children = target(file, bound + CHILDREN_AT, 8ull * count), *moves = target(file, bound + TRANSFORMS_AT, 64ull * count);
	for (uint32_t i = 0; children && moves && i < count; i++) {
		const uint8_t *child = target(file, children + 8 * i, COMPOSITE_BYTES);
		if (!child) {
			continue;
		}
		transform joined;
		for (int row = 0; row < 4; row++) {
			vec turned = apply(to_world, vec_at(moves + 64 * i + 16 * row));
			vec origin = row < 3 ? (vec){to_world->m[3][0], to_world->m[3][1], to_world->m[3][2]} : (vec){0, 0, 0};
			turned = sub(turned, origin);
			memcpy(joined.m[row], &turned, sizeof(turned));
		}
		add_bound(out, file, child, &joined, depth + 1);
	}
}

static void add_collision(struct triangles *out, struct bytes archive, const struct collision *c, const transform *to_world) {
	uint8_t *decoded = malloc(c->decoded);
	if (decoded && decode_resource(archive.data + c->at, c->stored, c->system, c->decoded, decoded) == (long)c->decoded) {
		add_bound(out, (struct bytes){decoded, c->decoded}, decoded, to_world, 0);
	}
	free(decoded);
}

// Distance to the first triangle, from either face, or REACH.
static float hit(const struct triangles *t, vec from, vec way) {
	float nearest = REACH;
	for (size_t i = 0; i < t->count; i++) {
		const vec *c = t->corners[i];
		vec e1 = sub(c[1], c[0]), e2 = sub(c[2], c[0]), p = cross(way, e2), s = sub(from, c[0]), q = cross(s, e1);
		float det = dot(e1, p);
		if (fabsf(det) < 1e-9f) {
			continue;
		}
		float u = dot(s, p) / det, v = dot(way, q) / det, distance = dot(e2, q) / det;
		if (u >= 0 && v >= 0 && u + v <= 1 && distance > 0 && distance < nearest) {
			nearest = distance;
		}
	}
	return nearest;
}

static int by_value(const void *a, const void *b) {
	float x = *(const float *)a, y = *(const float *)b;
	return x < y ? -1 : x > y;
}

// Seven measures of the side of the door that way leads to.
static void measure(const struct triangles *t, vec sill, vec way, float out[7]) {
	const vec up = {0, 0, 1}, down = {0, 0, -1}, left = {-way.y, way.x, 0}, right = {way.y, -way.x, 0};
	float ahead[9];
	for (int i = 0; i < 9; i++) {
		static const float across[3] = {-0.35f, 0, 0.35f}, height[3] = {0.35f, EYE, 1.8f};
		ahead[i] = hit(t, add(add(sill, times(left, across[i / 3])), times(up, height[i % 3])), way);
	}
	qsort(ahead, 9, sizeof(*ahead), by_value);
	vec eye = add(sill, times(up, EYE)), inside = add(eye, times(way, fminf(2, fmaxf(0.3f, ahead[0] - 0.3f))));
	float measures[7] = {ahead[0], ahead[4], hit(t, add(eye, way), up), hit(t, add(eye, times(way, 2.5f)), up),
	                     hit(t, inside, left), hit(t, inside, right), hit(t, add(eye, way), down)};
	memcpy(out, measures, sizeof(measures));
}

static int near_box(const struct collision *c, vec p) {
	return c->low.x - REACH < p.x && p.x < c->high.x + REACH && c->low.y - REACH < p.y && p.y < c->high.y + REACH &&
	       c->low.z - REACH < p.z && p.z < c->high.z + REACH;
}

static int near_placed(const struct placement *p, vec point) {
	vec middle = times(add(p->collision->low, p->collision->high), 0.5f), half = sub(p->collision->high, middle);
	vec away = sub(apply(&p->to_world, middle), point);
	float size = sqrtf(p->to_world.m[0][0] * p->to_world.m[0][0] + p->to_world.m[0][1] * p->to_world.m[0][1] + 1);
	return sqrtf(dot(away, away)) < REACH * 1.8f + size * sqrtf(dot(half, half));
}

static float extent(const struct collision *c) {
	return fmaxf(fmaxf(fmaxf(fabsf(c->low.x), fabsf(c->high.x)), fmaxf(fabsf(c->low.y), fabsf(c->high.y))), fmaxf(fabsf(c->low.z), fabsf(c->high.z)));
}

static struct bytes map_file(const char *path) {
	int fd = open(path, O_RDONLY);
	struct stat st;
	if (fd < 0 || fstat(fd, &st) < 0) {
		return (struct bytes){0};
	}
	const uint8_t *data = mmap(NULL, st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
	close(fd);
	return data == MAP_FAILED ? (struct bytes){0} : (struct bytes){data, st.st_size};
}

static void index_row(struct bytes archive, const struct rpf9_table *t, uint32_t row, uint64_t base) {
	size_t size;
	const uint8_t *location = rpf9_value(t, row, rpf9_column_index(t, RPF9_LOCATION_RESOURCE), &size);
	int box_column = rpf9_column_index(t, BOX_COLUMN), name_column = rpf9_column_index(t, NAME_COLUMN);
	if (!location || location[VERSION_AT] != COLLISION_VERSION || box_column < 0 || name_column < 0) {
		return;
	}
	const uint8_t *box = rpf9_value(t, row, box_column, &size), *name = rpf9_value(t, row, name_column, &size);
	struct rpf9_location where = rpf9_location(t, row);
	uint64_t at = base + where.offset;
	if (!box || !name || !where.decoded || where.decoded > MAX_DECODED || at > archive.size || where.stored > archive.size - at) {
		return;
	}
	static size_t room;
	if (collision_count == room) {
		room = room ? 2 * room : 1 << 16;
		collisions = realloc(collisions, room * sizeof(*collisions));
	}
	collisions[collision_count++] = (struct collision){rd64(name), at, where.stored, where.system, where.decoded, vec_at(box), vec_at(box + 12)};
}

static int by_name(const void *a, const void *b) {
	uint64_t x = ((const struct collision *)a)->name, y = ((const struct collision *)b)->name;
	return x < y ? -1 : x > y;
}

static int index_collisions(struct bytes archive, const char *folder) {
	DIR *dir = opendir(folder);
	if (!dir) {
		return -1;
	}
	for (struct dirent *e; (e = readdir(dir));) {
		char *end, path[4096];
		uint64_t base = strtoull(e->d_name, &end, 16);
		if (strcmp(end, ".toc.bin")) {
			continue;
		}
		snprintf(path, sizeof(path), "%s/%s", folder, e->d_name);
		struct bytes toc = map_file(path);
		struct rpf9_table t;
		if (!toc.data || rpf9_table_open(&t, toc.data, toc.size) || rpf9_column_index(&t, RPF9_LOCATION_RESOURCE) < 0) {
			continue;
		}
		for (uint32_t row = 0; row < t.rows; row++) {
			index_row(archive, &t, row, base);
		}
	}
	closedir(dir);
	qsort(collisions, collision_count, sizeof(*collisions), by_name);
	return 0;
}

static int load_placements(const char *path) {
	FILE *f = fopen(path, "r");
	if (!f) {
		return -1;
	}
	char *line = NULL;
	size_t cap = 0, room = 0;
	while (getline(&line, &cap, f) > 0) {
		char *hash = tsv_field(line, 1), *numbers = tsv_field(line, 2);
		float x, y, z, a, b, c, w, across, tall;
		if (!hash || !numbers || sscanf(numbers, "%f %f %f %f %f %f %f %f %f", &x, &y, &z, &a, &b, &c, &w, &across, &tall) != 9) {
			continue;
		}
		struct collision key = {.name = __builtin_bswap64(strtoull(hash, NULL, 16))};
		const struct collision *found = bsearch(&key, collisions, collision_count, sizeof(*collisions), by_name);
		if (!found || extent(found) >= MODEL_EXTENT * 10) {
			continue;
		}
		if (placement_count == room) {
			room = room ? 2 * room : 1 << 16;
			placements = realloc(placements, room * sizeof(*placements));
		}
		placements[placement_count++] = (struct placement){found, {{
		    {across * (1 - 2 * (b * b + c * c)), across * 2 * (a * b + c * w), across * 2 * (a * c - b * w)},
		    {across * 2 * (a * b - c * w), across * (1 - 2 * (a * a + c * c)), across * 2 * (b * c + a * w)},
		    {tall * 2 * (a * c + b * w), tall * 2 * (b * c - a * w), tall * (1 - 2 * (a * a + b * b))},
		    {x, y, z}}}};
	}
	free(line);
	fclose(f);
	return 0;
}

static void scan_door(struct bytes archive, const char *door) {
	static const transform same = {{{1, 0, 0}, {0, 1, 0}, {0, 0, 1}, {0, 0, 0}}};
	vec sill, way = {0, 0, 0};
	const char *numbers = tsv_field((char *)door, 2);
	if (!numbers || sscanf(numbers, "%f %f %f %f %f", &sill.x, &sill.y, &sill.z, &way.x, &way.y) != 5) {
		return;
	}
	struct triangles found = {.centre = add(sill, (vec){0, 0, EYE})};
	for (size_t i = 0; i < collision_count; i++) {
		if (near_box(&collisions[i], sill) && extent(&collisions[i]) > MODEL_EXTENT) {
			add_collision(&found, archive, &collisions[i], &same);
		}
	}
	for (size_t i = 0; i < placement_count; i++) {
		if (near_placed(&placements[i], sill)) {
			add_collision(&found, archive, placements[i].collision, &placements[i].to_world);
		}
	}
	float ahead[7], behind[7];
	measure(&found, sill, way, ahead);
	measure(&found, sill, times(way, -1), behind);
#pragma omp critical
	{
		printf("%s\t%zu", door, found.count);
		for (int i = 0; i < 14; i++) {
			printf("\t%.2f", i < 7 ? ahead[i] : behind[i - 7]);
		}
		printf("\n");
	}
	free(found.corners);
}

int main(int argc, char **argv) {
	if (argc != 5) {
		fprintf(stderr, "usage: %s ARCHIVE.rpf TABLE_DIR PLACEMENTS.tsv DOORS.tsv > SPOTS.tsv\n", argv[0]);
		return 2;
	}
	struct bytes archive = map_file(argv[1]);
	FILE *doors = fopen(argv[4], "r");
	if (!archive.data || !doors || index_collisions(archive, argv[2]) || load_placements(argv[3])) {
		perror("open");
		return 1;
	}
	fprintf(stderr, "%zu collision files, %zu placements of models with one\n", collision_count, placement_count);
	char **lines = NULL, *line = NULL;
	size_t count = 0, cap = 0;
	while (getline(&line, &cap, doors) > 0) {
		line[strcspn(line, "\n")] = 0;
		lines = realloc(lines, (count + 1) * sizeof(*lines));
		lines[count++] = strdup(line);
	}
#pragma omp parallel for schedule(dynamic)
	for (size_t i = 0; i < count; i++) {
		scan_door(archive, lines[i]);
	}
	return 0;
}
