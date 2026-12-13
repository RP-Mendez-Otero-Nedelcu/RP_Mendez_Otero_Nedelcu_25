from setuptools import setup


package_name = 'robot_info2'

setup(
    name=package_name,
    version='0.1.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', [f'resource/{package_name}']),
        (f'share/{package_name}', ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Game Team',
    maintainer_email='mendezlopez2006@gmail.com',
    description='ROS2 keyboard listener for the Food Court game.',
    license='MIT',
    entry_points={
        'console_scripts': [
            'robot_info2_node = robot_info2.robot_info2_node:main',
        ],
    },
)
