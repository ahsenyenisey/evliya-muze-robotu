cmake_minimum_required(VERSION 3.10)
project(evliya_navigation)

find_package(ament_cmake REQUIRED)

# Launch, ayar, dünya, harita ve RViz dosyalarını kurulum klasörüne kopyala
install(DIRECTORY launch config worlds maps rviz models
  DESTINATION share/${PROJECT_NAME})

# Devriye düğümü: "ros2 run evliya_navigation devriye.py" ile çalışsın
install(PROGRAMS scripts/devriye.py
  DESTINATION lib/${PROJECT_NAME})

ament_package()
