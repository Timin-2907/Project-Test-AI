docker exec -it mongodb_db bash

mongosh -u root -p example

use leaf_cpp_database

db.analysis_history.find().pretty()