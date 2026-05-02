#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from rclpy.action import ActionClient
from nav2_msgs.action import NavigateToPose
from geometry_msgs.msg import PoseStamped, Point
from visualization_msgs.msg import Marker, MarkerArray
from std_msgs.msg import ColorRGBA
from action_msgs.msg import GoalStatus
import csv, os, time


class FloorMarkingRobot(Node):
    def __init__(self):
        super().__init__('floor_marking_robot')
        self._nav  = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self._pub  = self.create_publisher(MarkerArray, '/floor_marks', 10)
        self._marks = MarkerArray()
        self._mid   = 0
        self._ok    = 0
        self._fail  = 0
        self.get_logger().info('============================')
        self.get_logger().info(' AMR FLOOR MARKING SYSTEM  ')
        self.get_logger().info('============================')

    def load_csv(self, path):
        wps = []
        with open(path) as f:
            for row in csv.DictReader(f):
                wps.append({
                    'label':  row['Label'].strip(),
                    'x':      float(row['X']),
                    'y':      float(row['Y']),
                    'action': row['Action'].strip().lower()
                })
        self.get_logger().info(f'Loaded {len(wps)} waypoints from CSV')
        return wps

    def go_to(self, x, y, label):
        self.get_logger().info(f'Navigating --> {label} ({x:.2f}, {y:.2f})')
        self._nav.wait_for_server()
        g = NavigateToPose.Goal()
        g.pose = PoseStamped()
        g.pose.header.frame_id = 'map'
        g.pose.header.stamp    = self.get_clock().now().to_msg()
        g.pose.pose.position.x = x
        g.pose.pose.position.y = y
        g.pose.pose.orientation.w = 1.0
        fut = self._nav.send_goal_async(g)
        rclpy.spin_until_future_complete(self, fut)
        gh = fut.result()
        if not gh.accepted:
            self.get_logger().warn(f'REJECTED: {label}')
            return False
        rfut = gh.get_result_async()
        t0 = time.time()
        while not rfut.done():
            rclpy.spin_once(self, timeout_sec=0.5)
            if time.time()-t0 > 90:
                self.get_logger().warn(f'TIMEOUT: {label}')
                gh.cancel_goal_async()
                return False
        if rfut.result().status == GoalStatus.STATUS_SUCCEEDED:
            self.get_logger().info(f'REACHED: {label}')
            return True
        self.get_logger().warn(f'FAILED: {label}')
        return False

    def mark_dot(self, x, y, label):
        m = Marker()
        m.header.frame_id = 'map'
        m.header.stamp    = self.get_clock().now().to_msg()
        m.ns     = 'marks'
        m.id     = self._mid; self._mid += 1
        m.type   = Marker.CYLINDER
        m.action = Marker.ADD
        m.pose.position.x  = x
        m.pose.position.y  = y
        m.pose.position.z  = 0.01
        m.pose.orientation.w = 1.0
        m.scale.x = 0.4
        m.scale.y = 0.4
        m.scale.z = 0.02
        m.color   = ColorRGBA(r=0.95, g=0.1, b=0.1, a=1.0)
        self._marks.markers.append(m)

        t = Marker()
        t.header.frame_id = 'map'
        t.header.stamp    = self.get_clock().now().to_msg()
        t.ns     = 'labels'
        t.id     = self._mid; self._mid += 1
        t.type   = Marker.TEXT_VIEW_FACING
        t.action = Marker.ADD
        t.pose.position.x  = x
        t.pose.position.y  = y
        t.pose.position.z  = 0.5
        t.pose.orientation.w = 1.0
        t.scale.z = 0.3
        t.color   = ColorRGBA(r=1.0, g=1.0, b=1.0, a=1.0)
        t.text    = label.replace('MARK_','').replace('_',' ')
        self._marks.markers.append(t)
        self._pub.publish(self._marks)

    def run(self, csv_path):
        wps = self.load_csv(csv_path)
        self.get_logger().info(f'Mission: {len(wps)} waypoints')
        time.sleep(3.0)

        for i, wp in enumerate(wps):
            self.get_logger().info(
                f'[{i+1}/{len(wps)}] {wp["label"]} | {wp["action"]}')

            ok = self.go_to(wp['x'], wp['y'], wp['label'])

            if ok and wp['action'] == 'pen_down':
                self.mark_dot(wp['x'], wp['y'], wp['label'])
                self.get_logger().info(
                    f'*** MARKED: {wp["label"]} at ({wp["x"]},{wp["y"]}) ***')
                self._ok += 1
            elif not ok:
                self._fail += 1

            time.sleep(0.5)

        self.get_logger().info('============================')
        self.get_logger().info('   MISSION COMPLETE!')
        self.get_logger().info(f'   Marked  : {self._ok} points')
        self.get_logger().info(f'   Failed  : {self._fail} points')
        self.get_logger().info(f'   Success : {100*self._ok/max(1,self._ok+self._fail):.0f}%')
        self.get_logger().info('============================')


def main(args=None):
    rclpy.init(args=args)
    robot = FloorMarkingRobot()
    csv_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', 'csv', 'waypoints.csv'))
    robot.run(csv_path)
    robot.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
