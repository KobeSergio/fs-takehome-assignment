.PHONY: changes

# Cross-file spec change timeline, newest first (collected from each spec file's Change history).
changes:
	@grep -H '^| CR-' docs/spec/*.md \
		| sed -E 's#^docs/spec/([^:]+):\| (CR-[0-9]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|.*#\2  \3 \1: \5#' \
		| sort -r -u
