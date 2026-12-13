"""Log keyboard commands sent by the Food Court ROS1 control node."""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class RobotInfo2Node(Node):
    def __init__(self):
        super().__init__('robot_info2_node')
        self.keyboard_subscription = self.create_subscription(
            String, '/keyboard_control', self.on_keyboard_command, 10
        )
        self.get_logger().info('Listening on /keyboard_control.')

    def on_keyboard_command(self, message):
        self.get_logger().info(f'Keyboard command received: {message.data}')


def main(args=None):
    rclpy.init(args=args)
    node = RobotInfo2Node()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
