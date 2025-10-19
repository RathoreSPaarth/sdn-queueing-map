P4C = p4c-bm2-ss
P4C_ARGS = --p4v 16

BUILD_DIR = build
P4_SOURCE = switch.p4
P4_COMPILED = $(BUILD_DIR)/switch.json

all: $(P4_COMPILED)

$(BUILD_DIR):
	mkdir -p $(BUILD_DIR)

$(P4_COMPILED): $(P4_SOURCE) includes/headers.p4 | $(BUILD_DIR)
	$(P4C) $(P4C_ARGS) -o $@ $(P4_SOURCE)

clean:
	rm -rf $(BUILD_DIR)

.PHONY: all clean