#!/usr/bin/env python3
"""control_node: reads the keyboard and publishes commands on /keyboard_control."""

import os
import select
import sys

import rospy
from std_msgs.msg import String

if os.name != 'nt':
    import termios
    import tty


class ControlNode:
    """Non-blocking terminal key listener publishing UPPERCASE commands."""

    ESCAPE_KEYS = {'[A': 'UP', '[B': 'DOWN', '[C': 'RIGHT', '[D': 'LEFT'}
    SINGLE_KEYS = {' ': 'SPACE', 'p': 'PAUSE', 'P': 'PAUSE', 'r': 'RESTART', 'R': 'RESTART',
                   '\n': 'ENTER', '\r': 'ENTER', 'q': 'QUIT', 'Q': 'QUIT'}

    def __init__(self):
        rospy.init_node('control_node')
        self.pub = rospy.Publisher('/keyboard_control', String, queue_size=10)
        self.fd = sys.stdin.fileno()
        self.old_settings = None
        rospy.on_shutdown(self.restore_terminal)
        rospy.loginfo("control_node started. Use the arrow keys (SPACE dash, P pause, "
                      "R restart, Q quit, Ctrl+C exit).")

    def setup_terminal(self):
        self.old_settings = termios.tcgetattr(self.fd)
        tty.setcbreak(self.fd)

    def restore_terminal(self):
        if self.old_settings is not None:
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.old_settings)
            self.old_settings = None

    def read_char(self, timeout):
        if select.select([sys.stdin], [], [], timeout)[0]:
            return os.read(self.fd, 1).decode(errors='ignore')
        return ''

    def read_command(self):
        """Return the command for the pressed key, or None."""
        char = self.read_char(0.1)
        if not char:
            return None
        if char == '\x1b':
            seq = self.read_char(0.01) + self.read_char(0.01)
            return self.ESCAPE_KEYS.get(seq)
        return self.SINGLE_KEYS.get(char)

    def run(self):
        self.setup_terminal()
        try:
            while not rospy.is_shutdown():
                command = self.read_command()
                if command is not None:
                    self.pub.publish(String(data=command))
                    rospy.loginfo("Key command published: %s", command)
        finally:
            self.restore_terminal()
            rospy.loginfo("control_node terminal restored.")


if __name__ == '__main__':
    try:
        ControlNode().run()
    except rospy.ROSInterruptException:
        pass
