// Lists the map files that hold occluders, the shapes that hide what is behind them, of either kind.
//
// usage: occluders ARCHIVE.rpf TABLE_DIR PREFIX >> OUT.tsv      (sorted, that is occluder_files.tsv)
//   TABLE_DIR: the decrypted tables of the archives in it, BASE.toc.bin; PREFIX: the archive's name
// Prints for each: the prefix, the table's place in the archive in hex, the file's name, how many blocks of boxes and of shapes it has, and
// the box of all that is in it.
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
#define MAP_VERSION 73
#define NAME_COLUMN 0x73BCB72DCE74F11Full
#define BOX_COLUMN 0x658E1EF6E7B629CAull // the box of what is in a map file is at BOX_AT in its value
#define BOX_AT 48
#define MAX_DECODED (256u << 20)
#define SYSTEM_BASE 0x50000000u

// A parsed file: its blocks, 16 bytes each, start with the type of what is in them.
#define BLOCKS_AT 0x38
#define BLOCK_COUNT_AT 0x4C
#define BLOCK_BYTES 16
#define BOX_TYPE 0x3A282E1Du
#define SHAPE_TYPE 0xA36C4EADu

struct bytes {
	const uint8_t *data;
	size_t size;
};

struct map_file {
	uint64_t table, at, stored, system, decoded;
	uint8_t name[8];
	float box[6];
};

static struct map_file *files;
static size_t file_count, file_room;

static struct bytes map_whole(const char *path) {
	int fd = open(path, O_RDONLY);
	struct stat st;
	if (fd < 0 || fstat(fd, &st) < 0) {
		return (struct bytes){0};
	}
	const uint8_t *data = mmap(NULL, st.st_size, PROT_READ, MAP_PRIVATE, fd, 0);
	close(fd);
	return data == MAP_FAILED ? (struct bytes){0} : (struct bytes){data, st.st_size};
}

static void index_table(struct bytes archive, struct bytes table, uint64_t base) {
	struct rpf9_table t;
	if (!table.data || rpf9_table_open(&t, table.data, table.size)) {
		return;
	}
	int location = rpf9_column_index(&t, RPF9_LOCATION_RESOURCE), name = rpf9_column_index(&t, NAME_COLUMN), box = rpf9_column_index(&t, BOX_COLUMN);
	if (location < 0 || name < 0 || box < 0) {
		return;
	}
	for (uint32_t row = 0; row < t.rows; row++) {
		size_t location_size = 0, name_size = 0, box_size = 0;
		const uint8_t *place = rpf9_value(&t, row, location, &location_size);
		if (!place || location_size <= VERSION_AT || place[VERSION_AT] != MAP_VERSION) {
			continue;
		}
		const uint8_t *named = rpf9_value(&t, row, name, &name_size), *around = rpf9_value(&t, row, box, &box_size);
		struct rpf9_location w = rpf9_location(&t, row);
		if (!named || name_size < 8 || !around || box_size < BOX_AT + sizeof(files->box) || w.decoded > MAX_DECODED ||
		    base + w.offset > archive.size || w.stored > archive.size - base - w.offset) {
			continue;
		}
		if (file_count == file_room) {
			file_room = file_room ? 2 * file_room : 4096;
			files = realloc(files, file_room * sizeof(*files));
		}
		struct map_file *f = &files[file_count++];
		*f = (struct map_file){base, base + w.offset, w.stored, w.system, w.decoded};
		memcpy(f->name, named, sizeof(f->name));
		memcpy(f->box, around + BOX_AT, sizeof(f->box));
	}
}

static int index_tables(struct bytes archive, const char *folder) {
	DIR *dir = opendir(folder);
	if (!dir) {
		return -1;
	}
	for (struct dirent *entry; (entry = readdir(dir));) {
		char *end, path[4096];
		uint64_t base = strtoull(entry->d_name, &end, 16);
		if (strcmp(end, ".toc.bin")) {
			continue;
		}
		snprintf(path, sizeof(path), "%s/%s", folder, entry->d_name);
		struct bytes table = map_whole(path);
		index_table(archive, table, base);
		if (table.data) {
			munmap((void *)table.data, table.size);
		}
	}
	closedir(dir);
	return 0;
}

static void look_at(struct bytes archive, const struct map_file *f, const char *prefix) {
	const uint8_t *stored = archive.data + f->at;
	uint8_t *content = malloc(f->decoded);
	if (!content || f->decoded < BLOCK_COUNT_AT + 2 || decode_resource(stored, f->stored, f->system, f->decoded, content) != (long)f->decoded) {
#pragma omp critical
		fprintf(stderr, "cannot read a map file at %llx\n", (unsigned long long)f->at);
		free(content);
		return;
	}
	uint64_t blocks = t_rd64(content + BLOCKS_AT) - SYSTEM_BASE;
	unsigned count = t_rd16(content + BLOCK_COUNT_AT), boxes = 0, shapes = 0;
	for (unsigned i = 0; i < count && blocks < f->decoded && blocks + (i + 1) * BLOCK_BYTES <= f->decoded; i++) {
		uint32_t type = t_rd32(content + blocks + i * BLOCK_BYTES);
		boxes += type == BOX_TYPE;
		shapes += type == SHAPE_TYPE;
	}
	free(content);
	if (!boxes && !shapes) {
		return;
	}
#pragma omp critical
	{
		printf("%s\t%llx\t", prefix, (unsigned long long)f->table);
		for (int i = 0; i < 8; i++) {
			printf("%02x", f->name[i]);
		}
		printf("\t%u\t%u", boxes, shapes);
		for (int i = 0; i < 6; i++) {
			printf("\t%.1f", f->box[i]);
		}
		printf("\n");
	}
}

int main(int argc, char **argv) {
	if (argc != 4) {
		fprintf(stderr, "usage: %s ARCHIVE.rpf TABLE_DIR PREFIX\n", argv[0]);
		return 2;
	}
	struct bytes archive = map_whole(argv[1]);
	if (!archive.data || index_tables(archive, argv[2])) {
		perror("open");
		return 1;
	}
#pragma omp parallel for schedule(dynamic)
	for (size_t i = 0; i < file_count; i++) {
		look_at(archive, &files[i], argv[3]);
	}
	fprintf(stderr, "%s: %zu map files\n", argv[3], file_count);
	return 0;
}
