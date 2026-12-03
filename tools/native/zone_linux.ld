/* The zone before the read-only data (tools/native/zone.py): the crt start files come first in the link and
   bring a .rodata, so without this lld puts all of .rodata (megabytes of it) between the headers and the zone,
   and the zone no longer starts within ZONE_LO of the program's base (host/complete.c). INSERT keeps the rest
   of lld's default layout. */
SECTIONS { .revo_zone : { *(.revo_zone) } } INSERT BEFORE .rodata;
