#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
UE5 Remote Python Executor - 命令行工具

用于向当前运行的虚幻引擎 5 发送并执行 Python 脚本。

用法:
    ue a.py [参数...]
    ue --list                    # 列出所有可用的 UE5 实例
    ue -s "print('hello')"       # 执行单条语句

依赖:
    - UE5 编辑器需要启用 PythonScriptPlugin
    - 编辑器设置中启用 "Enable Remote Execution" 和 "Auto Load Python Scripts"
"""

import sys
import os
import argparse
import time
import logging

# 添加 UE5 Python 脚本插件路径到 sys.path
UE_PLUGIN_PATH = r"F:\UE_Engine\UE_5.6\Engine\Plugins\Experimental\PythonScriptPlugin\Content\Python"
if os.path.exists(UE_PLUGIN_PATH) and UE_PLUGIN_PATH not in sys.path:
    sys.path.insert(0, UE_PLUGIN_PATH)

try:
    from remote_execution import (
        RemoteExecution,
        RemoteExecutionConfig,
        MODE_EXEC_FILE,
        MODE_EXEC_STATEMENT,
        MODE_EVAL_STATEMENT,
    )
except ImportError as e:
    print(f"错误: 无法导入 remote_execution 模块: {e}")
    print(f"请确保 UE5 PythonScriptPlugin 路径存在: {UE_PLUGIN_PATH}")
    sys.exit(1)


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class UE5RemoteExecutor:
    """UE5 远程执行器"""

    def __init__(self, multicast_group: str = '239.0.0.1', multicast_port: int = 6766):
        self.config = RemoteExecutionConfig()
        self.config.multicast_group_endpoint = (multicast_group, multicast_port)
        self.remote_exec = RemoteExecution(self.config)
        self.connected_node = None

    def discover_nodes(self, timeout: float = 3.0) -> list:
        """
        发现网络中所有运行中的 UE5 实例

        Args:
            timeout: discovery timeout in seconds

        Returns:
            list of discovered nodes
        """
        self.remote_exec.start()
        time.sleep(timeout)

        nodes = self.remote_exec.remote_nodes
        logger.info(f"发现 {len(nodes)} 个 UE5 实例")

        for i, node in enumerate(nodes):
            logger.info(f"  [{i}] {node.get('name', 'Unknown')}")
            logger.info(f"      项目: {node.get('project', 'N/A')}")
            logger.info(f"      版本: {node.get('engine_version', 'N/A')}")
            logger.info(f"      节点ID: {node.get('node_id', 'N/A')}")

        return nodes

    def connect_to_node(self, node_id: str = None, index: int = None) -> bool:
        """
        连接到指定的 UE5 实例

        Args:
            node_id: 节点 ID
            index: 节点索引（如果不知道 node_id，可以用索引）

        Returns:
            True if connection successful
        """
        nodes = self.discover_nodes()

        if not nodes:
            print("错误: 没有发现运行中的 UE5 实例")
            print("请确保:")
            print("  1. UE5 编辑器正在运行")
            print("  2. PythonScriptPlugin 已启用")
            print("  3. 编辑器设置中启用了远程执行 (Enable Remote Execution)")
            return False

        # Select node
        if node_id:
            target_node = next((n for n in nodes if n.get('node_id') == node_id), None)
        elif index is not None:
            if 0 <= index < len(nodes):
                target_node = nodes[index]
            else:
                print(f"错误: 无效的索引 {index}，有效范围: 0-{len(nodes)-1}")
                return False
        else:
            # Default to first node
            target_node = nodes[0]

        if not target_node:
            print("错误: 指定的节点不存在")
            return False

        try:
            self.remote_exec.open_command_connection(target_node['node_id'])
            self.connected_node = target_node
            logger.info(f"已连接到: {target_node.get('name', 'Unknown')}")
            return True
        except Exception as e:
            print(f"连接失败: {e}")
            return False

    def execute_file(self, script_path: str, *args) -> dict:
        """
        在 UE5 中执行 Python 脚本文件

        Args:
            script_path: Python 脚本路径
            *args: 传递给脚本的参数

        Returns:
            execution result dict
        """
        if not self.remote_exec.has_command_connection():
            if not self.connect_to_node():
                return {'success': False, 'result': 'Not connected'}

        # Convert relative path to absolute path
        abs_script_path = os.path.abspath(script_path)
        # Change to the parent directory of the script so relative paths in the script work correctly
        script_dir = os.path.dirname(abs_script_path)
        parent_dir = os.path.dirname(script_dir)
        
        if not os.path.exists(abs_script_path):
            print(f"错误: 脚本文件不存在: {abs_script_path}")
            return {'success': False, 'result': f'File not found: {abs_script_path}'}

        # Escape backslashes for Python string
        escaped_path = abs_script_path.replace('\\', '\\\\')
        escaped_dir = parent_dir.replace('\\', '\\\\')
        
        # Use triple quotes to avoid issues with quotes in paths
        command = f"import os; os.chdir(\"\"\"{escaped_dir}\"\"\"); exec(open(\"\"\"{escaped_path}\"\"\").read())"

        logger.info(f"执行脚本: {abs_script_path}")
        result = self.remote_exec.run_command(
            command,
            exec_mode=MODE_EXEC_STATEMENT,
            raise_on_failure=False
        )

        return result

    def execute_statement(self, statement: str) -> dict:
        """
        在 UE5 中执行单条 Python 语句

        Args:
            statement: Python 语句

        Returns:
            execution result dict
        """
        if not self.remote_exec.has_command_connection():
            if not self.connect_to_node():
                return {'success': False, 'result': 'Not connected'}

        logger.info(f"执行语句: {statement[:50]}{'...' if len(statement) > 50 else ''}")
        result = self.remote_exec.run_command(
            statement,
            exec_mode=MODE_EXEC_STATEMENT,
            raise_on_failure=False
        )

        return result

    def execute_code(self, code: str, mode: str = MODE_EXEC_STATEMENT) -> dict:
        """
        执行 Python 代码

        Args:
            code: Python 代码
            mode: 执行模式

        Returns:
            execution result dict
        """
        if not self.remote_exec.has_command_connection():
            if not self.connect_to_node():
                return {'success': False, 'result': 'Not connected'}

        result = self.remote_exec.run_command(
            code,
            exec_mode=mode,
            raise_on_failure=False
        )

        return result

    def disconnect(self):
        """断开连接"""
        self.remote_exec.stop()
        logger.info("已断开连接")


def main():
    parser = argparse.ArgumentParser(
        description='UE5 Remote Python Executor - 向虚幻引擎 5 发送 Python 脚本',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
示例:
  %(prog)s my_script.py                    # 执行脚本
  %(prog)s my_script.py arg1 arg2          # 执行脚本并传递参数
  %(prog)s -s "print('hello')"             # 执行单条语句
  %(prog)s --list                           # 列出所有 UE5 实例
  %(prog)s --node-index 1 my_script.py      # 连接到第2个实例并执行

注意:
  - UE5 编辑器需要启用 PythonScriptPlugin
  - 在编辑器设置中启用 "Enable Remote Execution"
  - 确保编辑器防火墙允许 UDP 6766 和 TCP 6776 端口通信
'''
    )

    parser.add_argument(
        'script',
        nargs='?',
        help='要执行的 Python 脚本路径'
    )

    parser.add_argument(
        'args',
        nargs='*',
        help='传递给脚本的参数'
    )

    parser.add_argument(
        '-s', '--statement',
        metavar='CODE',
        help='执行单条 Python 语句'
    )

    parser.add_argument(
        '-l', '--list',
        action='store_true',
        help='列出所有可用的 UE5 实例'
    )

    parser.add_argument(
        '-n', '--node-id',
        metavar='ID',
        help='指定连接的节点 ID'
    )

    parser.add_argument(
        '-i', '--node-index',
        type=int,
        metavar='N',
        help='指定连接的节点索引 (0, 1, 2...)'
    )

    parser.add_argument(
        '-t', '--timeout',
        type=float,
        default=3.0,
        metavar='SECONDS',
        help='节点发现超时时间 (默认: 3秒)'
    )

    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='显示详细输出'
    )

    args = parser.parse_args()

    # Set verbose logging
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    executor = UE5RemoteExecutor()

    try:
        # List nodes mode
        if args.list:
            nodes = executor.discover_nodes(timeout=args.timeout)
            if nodes:
                print(f"\n发现 {len(nodes)} 个 UE5 实例:")
                for i, node in enumerate(nodes):
                    print(f"\n  [{i}] {node.get('name', 'Unknown')}")
                    print(f"      项目: {node.get('project', 'N/A')}")
                    print(f"      版本: {node.get('engine_version', 'N/A')}")
                    print(f"      节点ID: {node.get('node_id', 'N/A')}")
            else:
                print("没有发现运行中的 UE5 实例")
            return 0

        # Execute statement mode
        if args.statement:
            if args.script:
                print("错误: 不能同时使用 -s/--statement 和脚本路径")
                return 1

            if not executor.connect_to_node(node_id=args.node_id, index=args.node_index):
                return 1

            result = executor.execute_statement(args.statement)
            print_result(result)
            return 0 if result.get('success') else 1

        # Execute script mode
        if args.script:
            if not executor.connect_to_node(node_id=args.node_id, index=args.node_index):
                return 1

            result = executor.execute_file(args.script, *args.args)
            print_result(result)
            return 0 if result.get('success') else 1

        # No action specified
        parser.print_help()
        return 0

    except KeyboardInterrupt:
        print("\n已取消")
        return 130
    finally:
        executor.disconnect()


def print_result(result: dict):
    """打印执行结果"""
    if result.get('success'):
        result_data = result.get('result')
        if result_data and result_data.strip():
            print("\n--- 执行结果 ---")
            print(result_data)
            print("--- 执行成功 ---")
        else:
            print("执行成功")
    else:
        print("\n!!! 执行失败 !!!")
        print(result.get('result', 'Unknown error'))


if __name__ == '__main__':
    sys.exit(main())
