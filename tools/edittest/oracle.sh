#!/bin/sh
# SPDX-License-Identifier: MIT
# Space even the smallest retry batches apart on a cold reference cache.
sleep 2
exec "$EDITTEST_MSCORE" "$@"
