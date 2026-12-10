cmake_minimum_required(VERSION 3.10)
project(evliya_navigation)

find_package(ament_cmake REQUIRED)

# Launch, ayar, dünya, harita ve RViz dosyalarını kurulum klasörüne kopyala
install(DIRECTORY launch config worlds maps rviz
  DESTINATION share/${PROJECT_NAME})

ament_package()
