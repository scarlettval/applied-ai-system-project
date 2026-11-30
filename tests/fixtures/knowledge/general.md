## Medication on schedule
species: any
category: meds
required: if_scheduled
severity: high

Give test medication as prescribed and do not skip doses.

## Cat play
species: cat
category: enrichment
min_minutes_per_day: 15
required: always
severity: medium

Test cats need 15 minutes of play.

## Broken section with no species
category: walk

This section should be skipped by the loader.

## Bad minutes value
species: dog
category: grooming
min_minutes_per_day: lots
required: if_scheduled

Brush test dogs sometimes.
