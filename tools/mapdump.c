// Dump every model definition and placement in an RPF9 archive's map files as text.
//
// usage: mapdump ARCHIVE.rpf TABLE_DIR NAMES.tsv OUT_PREFIX
//   TABLE_DIR: the decrypted tables of the archive's nested archives, <offset>.toc.bin
//   NAMES.tsv: name hash, name
// Writes OUT_PREFIX.models.tsv, .placements.tsv, .needs.tsv (the model files each map file has the game load) and
// .interiors.tsv (the table's record of each placed interior). Columns: see the headers it prints. A model kind of 1
// is a plain model, 3 a breakable one.
#include <dirent.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#include "rpf9_decode.h"
#include "rpf9_table.h"

#define VERSION_AT 16 // byte of a resource location record
#define PLACEMENTS_VERSION 73
#define MODELS_VERSION 74
#define NAME_COLUMN 0x73BCB72DCE74F11Full
#define JOAAT_COLUMN 0xB7076B6245D35FB5ull
#define NEEDS_COLUMN 0xEA2E64902A50E4B8ull // {u32, u32 offset from the value, u32 count} of u32 file names
#define NEEDS_SIZE 12
#define INTERIOR_COLUMN 0x938FA71DA04CF30Dull // {u64 id, u64, u32 openings, u32 joaat, u64 name, xyz, min, max, rotation, list, flag}
#define INTERIOR_SIZE 96
#define MAX_DECODED (256u << 20)

#define SYSTEM_BASE 0x50000000u
#define TAG_AT 0x10
#define STRUCTS_AT 0x28
#define BLOCKS_AT 0x38
#define COUNTS_AT 0x48
#define STRUCT_DEF 32
#define MEMBER 16
#define BLOCK_DEF 16

#define MODEL_TYPE 0x82D6FC83u
#define PLACEMENT_TYPE 0xCE501483u
#define F_MODEL_HASH 0x8BFB6095u
#define F_NAME 0x66D9CB52u
#define F_MIN 0xD9EF8236u
#define F_MAX 0xE78AA618u
#define F_ASSET_KIND 0x07D164A8u
#define F_LOD_DISTANCE 0xBF74DFA7u
#define F_PLACED_MODEL 0xC8A7B90Au
#define F_POSITION 0x01166164u
#define F_ROTATION 0x77DD4010u
#define F_FLAGS 0x67D26872u
#define F_SCALE_XY 0x9CA32637u
#define F_SCALE_Z 0x10FB7C42u

struct name {
	uint64_t hash;
	char *text;
};

struct file {
	const uint8_t *data;
	size_t size;
};

struct output {
	FILE *models, *placements, *needs, *interiors;
};

static struct name *names;
static size_t name_count;

static int by_hash(const void *a, const void *b) {
	uint64_t x = ((const struct name *)a)->hash, y = ((const struct name *)b)->hash;
	return x < y ? -1 : x > y;
}

static int load_names(const char *path) {
	FILE *f = fopen(path, "r");
	if (!f) {
		return -1;
	}
	char *line = NULL;
	size_t cap = 0, room = 0;
	while (getline(&line, &cap, f) > 0) {
		char *text = tsv_field(line, 1);
		if (!text) {
			continue;
		}
		text[strcspn(text, "\n")] = 0;
		if (name_count == room) {
			room = room ? 2 * room : 1 << 16;
			names = realloc(names, room * sizeof(*names));
		}
		names[name_count++] = (struct name){__builtin_bswap64(strtoull(line, NULL, 16)), strdup(text)};
	}
	free(line);
	fclose(f);
	qsort(names, name_count, sizeof(*names), by_hash);
	return 0;
}

static const char *name_of(uint64_t hash) {
	struct name key = {hash, NULL};
	const struct name *found = bsearch(&key, names, name_count, sizeof(*names), by_hash);
	return found ? found->text : "?";
}

static struct file map_file(const char *path) {
	struct file out = {0};
	int fd = open(path, O_RDONLY);
	struct stat st;
	if (fd < 0 || fstat(fd, &st) < 0) {
		return out;
	}
	const uint8_t *data = mmap(NULL, st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
	close(fd);
	if (data != MAP_FAILED) {
		out = (struct file){data, st.st_size};
	}
	return out;
}

// Pointer to size bytes at the virtual address stored at offset at, or NULL.
static const uint8_t *target(struct file r, size_t at, size_t size) {
	uint64_t pos = rd64(r.data + at) - SYSTEM_BASE;
	return pos <= r.size && size <= r.size - pos ? r.data + pos : NULL;
}

struct layout {
	const uint8_t *members;
	uint32_t count, size;
};

// The definition of a struct type in this file; size 0 when it has none.
static struct layout find_layout(struct file r, uint32_t type) {
	struct layout none = {0};
	uint16_t count = t_rd16(r.data + COUNTS_AT);
	const uint8_t *defs = target(r, STRUCTS_AT, (size_t)count * STRUCT_DEF);
	for (uint32_t i = 0; defs && i < count; i++) {
		const uint8_t *def = defs + i * STRUCT_DEF;
		if (rd32(def) != type) {
			continue;
		}
		struct layout l = {NULL, t_rd16(def + 30), rd32(def + 24)};
		l.members = target(r, def + 16 - r.data, (size_t)l.count * MEMBER);
		return l.members ? l : none;
	}
	return none;
}

// Pointer to a field of size bytes in a record, or NULL.
static const uint8_t *field(struct layout l, const uint8_t *record, uint32_t name, size_t size) {
	for (uint32_t i = 0; i < l.count; i++) {
		const uint8_t *m = l.members + i * MEMBER;
		if (rd32(m) == name && rd32(m + 4) + size <= l.size) {
			return record + rd32(m + 4);
		}
	}
	return NULL;
}

static float f32(const uint8_t *p, int i) {
	float v;
	memcpy(&v, p + 4 * i, 4);
	return v;
}

static void write_model(FILE *out, struct layout l, const uint8_t *record, uint64_t file, uint32_t file32) {
	const uint8_t *hash = field(l, record, F_MODEL_HASH, 8), *name = field(l, record, F_NAME, 4);
	const uint8_t *lo = field(l, record, F_MIN, 12), *hi = field(l, record, F_MAX, 12);
	const uint8_t *kind = field(l, record, F_ASSET_KIND, 1), *lod = field(l, record, F_LOD_DISTANCE, 4);
	if (!hash || !name || !lo || !hi || !kind || !lod) {
		return;
	}
	fprintf(out, "%s\t%016lx\t%08x\t%d\t%g\t%.3f\t%.3f\t%.3f\t%.3f\t%.3f\t%.3f\t%016lx\t%08x\t%s\n", name_of(rd64(hash)),
	        rd64(hash), rd32(name), *kind, f32(lod, 0), f32(lo, 0), f32(lo, 1), f32(lo, 2), f32(hi, 0),
	        f32(hi, 1), f32(hi, 2), __builtin_bswap64(file), file32, name_of(file));
}

static void write_placement(FILE *out, struct layout l, const uint8_t *record, uint64_t file) {
	const uint8_t *model = field(l, record, F_PLACED_MODEL, 8), *at = field(l, record, F_POSITION, 12);
	const uint8_t *turn = field(l, record, F_ROTATION, 16), *flags = field(l, record, F_FLAGS, 4);
	const uint8_t *xy = field(l, record, F_SCALE_XY, 4), *z = field(l, record, F_SCALE_Z, 4);
	if (!model || !at || !turn || !flags || !xy || !z) {
		return;
	}
	fprintf(out, "%s\t%016lx\t%.3f\t%.3f\t%.3f\t%.4f\t%.4f\t%.4f\t%.4f\t%.3f\t%.3f\t%08x\t%016lx\n", name_of(rd64(model)),
	        rd64(model), f32(at, 0), f32(at, 1), f32(at, 2), f32(turn, 0), f32(turn, 1), f32(turn, 2), f32(turn, 3), f32(xy, 0),
	        f32(z, 0), rd32(flags), __builtin_bswap64(file));
}

static void dump_records(struct file r, struct output out, uint64_t file, uint32_t file32) {
	uint16_t count = t_rd16(r.data + COUNTS_AT + 4);
	const uint8_t *blocks = target(r, BLOCKS_AT, (size_t)count * BLOCK_DEF);
	for (uint32_t i = 0; blocks && i < count; i++) {
		const uint8_t *block = blocks + i * BLOCK_DEF;
		uint32_t type = rd32(block), size = rd32(block + 4);
		if (type != MODEL_TYPE && type != PLACEMENT_TYPE) {
			continue;
		}
		struct layout l = find_layout(r, type);
		const uint8_t *data = target(r, block + 8 - r.data, size);
		for (uint32_t at = 0; data && l.size && at + l.size <= size; at += l.size) {
			if (type == MODEL_TYPE) {
				write_model(out.models, l, data + at, file, file32);
				continue;
			}
			write_placement(out.placements, l, data + at, file);
		}
	}
}

static void dump_needs(FILE *out, const struct rpf9_table *t, uint32_t row, uint64_t file) {
	int column = rpf9_column_index(t, NEEDS_COLUMN);
	size_t size;
	const uint8_t *value = column < 0 ? NULL : rpf9_value(t, row, column, &size);
	if (!value || size != NEEDS_SIZE) {
		return;
	}
	uint32_t offset = rd32(value + 4), count = rd32(value + 8);
	size_t room = t->len - (value - t->buf);
	if (offset > room || count > (room - offset) / 4) {
		return;
	}
	for (uint32_t i = 0; i < count; i++) {
		fprintf(out, "%016lx\t%08x\n", __builtin_bswap64(file), rd32(value + offset + 4 * i));
	}
}

static void dump_interior(FILE *out, const struct rpf9_table *t, uint32_t row, uint64_t file) {
	int column = rpf9_column_index(t, INTERIOR_COLUMN);
	size_t size;
	const uint8_t *value = column < 0 ? NULL : rpf9_value(t, row, column, &size);
	if (!value || size != INTERIOR_SIZE) {
		return;
	}
	fprintf(out, "%s\t%016lx\t%016lx\t%u\t%u\t%u\t%.3f\t%.3f\t%.3f\n", name_of(rd64(value + 24)), __builtin_bswap64(rd64(value + 24)),
	        __builtin_bswap64(file), rd32(value + 16), rd32(value + 88), rd32(value + 92), f32(value, 8), f32(value, 9), f32(value, 10));
}

// 1 when the row is a map file and was dumped, 0 when it is something else, -1 when it cannot be read.
static int dump_row(struct file archive, const struct rpf9_table *t, uint32_t row, uint64_t base, struct output out) {
	size_t size;
	const uint8_t *location = rpf9_value(t, row, rpf9_column_index(t, RPF9_LOCATION_RESOURCE), &size);
	if (!location || (location[VERSION_AT] != PLACEMENTS_VERSION && location[VERSION_AT] != MODELS_VERSION)) {
		return 0;
	}
	struct rpf9_location where = rpf9_location(t, row);
	uint64_t at = base + where.offset;
	if (!where.decoded || where.decoded > MAX_DECODED || at > archive.size || where.stored > archive.size - at) {
		return -1;
	}
	int name_column = rpf9_column_index(t, NAME_COLUMN), joaat_column = rpf9_column_index(t, JOAAT_COLUMN);
	const uint8_t *name = name_column < 0 ? NULL : rpf9_value(t, row, name_column, &size);
	const uint8_t *joaat = joaat_column < 0 ? NULL : rpf9_value(t, row, joaat_column, &size);
	uint8_t *decoded = malloc(where.decoded);
	int ok = decoded && decode_member(archive.data + at, where.stored, where.decoded, decoded) == (long)where.decoded;
	ok = ok && where.decoded > COUNTS_AT + 8 && !memcmp(decoded + TAG_AT, "0DRP", 4);
	if (ok) {
		dump_records((struct file){decoded, where.decoded}, out, name ? rd64(name) : 0, joaat ? rd32(joaat) : 0);
		dump_needs(out.needs, t, row, name ? rd64(name) : 0);
		dump_interior(out.interiors, t, row, name ? rd64(name) : 0);
	}
	free(decoded);
	return ok ? 1 : -1;
}

static FILE *create(const char *prefix, const char *suffix, const char *header) {
	char path[4096];
	snprintf(path, sizeof(path), "%s.%s.tsv", prefix, suffix);
	FILE *f = fopen(path, "w");
	if (!f) {
		perror(path);
		exit(1);
	}
	fprintf(f, "%s\n", header);
	return f;
}

int main(int argc, char **argv) {
	if (argc != 5) {
		fprintf(stderr, "usage: %s ARCHIVE.rpf TABLE_DIR NAMES.tsv OUT_PREFIX\n", argv[0]);
		return 2;
	}
	struct file archive = map_file(argv[1]);
	DIR *dir = opendir(argv[2]);
	if (!archive.data || !dir || load_names(argv[3])) {
		perror("open");
		return 1;
	}
	struct output out = {
	    create(argv[4], "models", "name\thash\tjoaat\tkind\tlod\tminx\tminy\tminz\tmaxx\tmaxy\tmaxz\tfile\tfile_joaat\tfile_name"),
	    create(argv[4], "placements", "name\thash\tx\ty\tz\tqx\tqy\tqz\tqw\tscale_xy\tscale_z\tflags\tfile"),
	    create(argv[4], "needs", "file\tmodel_file_joaat"),
	    create(argv[4], "interiors", "name\thash\tfile\topenings\touter_doors\tflag\tx\ty\tz")};
	size_t dumped = 0, unreadable = 0;
	for (struct dirent *e; (e = readdir(dir));) {
		char *end, path[4096];
		uint64_t base = strtoull(e->d_name, &end, 16);
		if (strcmp(end, ".toc.bin")) {
			continue;
		}
		snprintf(path, sizeof(path), "%s/%s", argv[2], e->d_name);
		struct file toc = map_file(path);
		struct rpf9_table t;
		if (!toc.data || rpf9_table_open(&t, toc.data, toc.size) || rpf9_column_index(&t, RPF9_LOCATION_RESOURCE) < 0) {
			continue;
		}
		for (uint32_t row = 0; row < t.rows; row++) {
			int result = dump_row(archive, &t, row, base, out);
			dumped += result > 0;
			unreadable += result < 0;
		}
		munmap((void *)toc.data, toc.size);
	}
	int failed = fclose(out.models) | fclose(out.placements) | fclose(out.needs) | fclose(out.interiors);
	fprintf(stderr, "%zu map files dumped, %zu unreadable\n", dumped, unreadable);
	return failed || !dumped;
}
