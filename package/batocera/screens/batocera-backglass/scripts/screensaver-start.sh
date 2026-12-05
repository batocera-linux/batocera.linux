#!/bin/sh

curl -G --data-urlencode "behavior=$1" "http://localhost:2033/screensaver"
