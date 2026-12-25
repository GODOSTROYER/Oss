
## emulated fix (compact each slice to its visible child, then call the same kernel), N=65536
| kernel / type | k | bytes now | bytes fixed | ms now | ms fixed | logically equal output |
|---|---:|---:|---:|---:|---:|---|
| sort List | 1 | 7340184 | 7602628 | 29.486 | 25.696 | true |
| sort List | 8 | 44041408 | 7605792 | 162.079 | 17.203 | true |
| sort List | 128 | 673205248 | 7660032 | 2590.166 | 11.234 | true |
| sort ListView | 1 | 7340184 | 7602648 | 25.852 | 26.655 | true |
| sort ListView | 8 | 44041408 | 7605952 | 174.741 | 25.734 | true |
| sort ListView | 128 | 673205248 | 7662592 | 2733.986 | 15.217 | true |
| sort Dictionary | 1 | 1966232 | 1966232 | 3.948 | 7.833 | true |
| sort Dictionary | 8 | 8389824 | 3542176 | 48.542 | 10.036 | true |
| sort Dictionary | 128 | 118508544 | 3590656 | 1074.299 | 12.107 | true |
| concat ListView | 2 | 4719120 | 2884784 | 0.669 | 1.016 | true |
| concat ListView | 8 | 17302256 | 2887024 | 6.506 | 0.825 | true |
| concat ListView | 128 | 268965296 | 2932144 | 186.814 | 0.853 | true |
