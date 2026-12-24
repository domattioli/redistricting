# Sources of the mesh size inputs

Census files. Publisher: Census Bureau, public domain.

| file | vintage | sha256 | licence |
|---|---|---|---|
| https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_place_500k.zip | 2020 cartographic boundaries, 1:500,000 | 0d177eb93798cfbc88cdcbafed401dc0a3e6d9b062f80a3d431d4f903a0fc0e4 | Census Bureau, public domain |
| https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_cousub_500k.zip | 2020 cartographic boundaries, 1:500,000 | 8b4af9019d8e72677f1181554cae996e470b0bb3b5ffc0d0a67a50ece4e6fc10 | Census Bureau, public domain |
| https://www2.census.gov/geo/tiger/TIGER2020/PRIMARYROADS/tl_2020_us_primaryroads.zip | TIGER/Line 2020 | 30ba1c46cc5a40305a8896a057f4f14dee7aec08f7dacea3e0fb68fec1cc172f | Census Bureau, public domain |
| https://www2.census.gov/programs-surveys/demo/tables/metro-micro/2020/commuting-flows-2020/table1.xlsx | 2016-2020 American Community Survey 5-year commuting flows | 1dbf52bede8af185ec487e193903e19332c9633cbb3da689afcc382fef7317ee | Census Bureau, public domain |

Files of this repository that are also read: site/data/<ST>.json (unit order, points, counties,
state outline), site/data/graphs/<ST>.json (edge order) and site/data/layers/<ST>.json (Natural Earth
rivers and lakes, and 2020 commuting zones; their sources are recorded in those files).

Connecticut: the commuting table uses the nine planning regions (09110 to 09190), while the block
groups use the eight old counties.
