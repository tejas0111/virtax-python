# Keep generated audio intermediates, previews and staged video outside the tree.
work=${FILM_WORK:-${TMPDIR:-/data/tmp}/virtax-launch-$(id -u)}
mkdir -p -m 700 "$work"
work=$(realpath "$work")
