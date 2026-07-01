#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gmail 邮件转发系统 - 高级版本
支持配置文件和环境变量
"""

import imaplib
import smtplib
import time
import logging
import json
import os
import sys
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import decode_header
from typing import List, Tuple, Optional
from pathlib import Path
from datetime import datetime


class ConfigManager:
    """配置管理器"""
    
    @staticmethod
    def load_config(config_file: str = 'config.json') -> dict:
        """加载配置文件"""
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"配置文件读取失败: {e}")
                sys.exit(1)
        
        # 从环境变量读取配置
        return {
            'gmail': {
                'email': os.getenv('GMAIL_EMAIL'),
                'app_password': os.getenv('GMAIL_PASSWORD')
            },
            'forward_to': {
                'email': os.getenv('FORWARD_TO_EMAIL'),
                'smtp_server': os.getenv('SMTP_SERVER'),
                'smtp_port': int(os.getenv('SMTP_PORT', '465')),
                'smtp_user': os.getenv('SMTP_USER'),
                'smtp_password': os.getenv('SMTP_PASSWORD')
            },
            'settings': {
                'check_interval_seconds': int(os.getenv('CHECK_INTERVAL', '300')),
                'enable_logging': os.getenv('ENABLE_LOGGING', 'true').lower() == 'true'
            }
        }


class Logger:
    """日志管理器"""
    
    @staticmethod
    def setup_logger(name: str, log_file: str = 'gmail_forwarder.log') -> logging.Logger:
        """设置日志记录器"""
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        
        # 文件处理器
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        
        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        
        # 格式化器
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger


class GmailForwarderAdvanced:
    """高级 Gmail 邮件转发器"""
    
    def __init__(self, config: dict, logger: logging.Logger):
        """初始化转发器"""
        self.config = config
        self.logger = logger
        
        # Gmail 配置
        self.gmail_email = config['gmail']['email']
        self.gmail_password = config['gmail']['app_password']
        
        # 转发配置
        self.forward_to = config['forward_to']['email']
        self.smtp_server = config['forward_to']['smtp_server']
        self.smtp_port = config['forward_to']['smtp_port']
        self.smtp_user = config['forward_to']['smtp_user']
        self.smtp_password = config['forward_to']['smtp_password']
        
        # 检查间隔
        self.check_interval = config['settings']['check_interval_seconds']
        
        # 已转发邮件记录
        self.forwarded_file = Path('forwarded_emails.json')
        self.forwarded_ids = self._load_forwarded_ids()
        
        # 验证配置
        self._validate_config()
    
    def _validate_config(self):
        """验证配置完整性"""
        required_fields = [
            ('gmail.email', self.gmail_email),
            ('gmail.password', self.gmail_password),
            ('forward_to.email', self.forward_to),
            ('smtp_server', self.smtp_server),
            ('smtp_user', self.smtp_user),
            ('smtp_password', self.smtp_password)
        ]
        
        for field_name, field_value in required_fields:
            if not field_value:
                self.logger.error(f"缺少配置: {field_name}")
                sys.exit(1)
    
    def _load_forwarded_ids(self) -> set:
        """加载已转发的邮件 ID"""
        if self.forwarded_file.exists():
            try:
                with open(self.forwarded_file, 'r') as f:
                    data = json.load(f)
                    return set(data.get('forwarded_ids', []))
            except Exception as e:
                self.logger.warning(f"无法读取已转发邮件记录: {e}")
        return set()
    
    def _save_forwarded_ids(self):
        """保存已转发的邮件 ID"""
        try:
            with open(self.forwarded_file, 'w') as f:
                json.dump({
                    'forwarded_ids': list(self.forwarded_ids),
                    'last_updated': datetime.now().isoformat()
                }, f, indent=2)
        except Exception as e:
            self.logger.error(f"无法保存已转发邮件记录: {e}")
    
    def _decode_header_value(self, header_value) -> str:
        """解码邮件头"""
        if header_value is None:
            return ""
        
        decoded_parts = []
        for part, encoding in decode_header(header_value):
            if isinstance(part, bytes):
                try:
                    decoded_parts.append(part.decode(encoding or 'utf-8'))
                except:
                    decoded_parts.append(part.decode('utf-8', errors='ignore'))
            else:
                decoded_parts.append(str(part))
        return ''.join(decoded_parts)
    
    def connect_gmail(self) -> Optional[imaplib.IMAP4_SSL]:
        """连接到 Gmail IMAP 服务器"""
        try:
            imap = imaplib.IMAP4_SSL('imap.gmail.com', 993)
            imap.login(self.gmail_email, self.gmail_password)
            self.logger.info(f"成功连接到 Gmail: {self.gmail_email}")
            return imap
        except Exception as e:
            self.logger.error(f"连接 Gmail 失败: {e}")
            return None
    
    def get_new_emails(self, imap: imaplib.IMAP4_SSL) -> List[Tuple[str, bytes]]:
        """获取未转发的新邮件"""
        try:
            imap.select('INBOX')
            status, messages = imap.search(None, 'UNSEEN')
            
            if status != 'OK':
                self.logger.warning("无法搜索未读邮件")
                return []
            
            email_ids = messages[0].split()
            new_emails = []
            
            for email_id in email_ids:
                email_id_str = email_id.decode()
                
                # 跳过已转发的邮件
                if email_id_str in self.forwarded_ids:
                    continue
                
                status, msg_data = imap.fetch(email_id, '(RFC822)')
                if status == 'OK':
                    new_emails.append((email_id_str, msg_data[0][1]))
            
            if new_emails:
                self.logger.info(f"找到 {len(new_emails)} 封新邮件")
            
            return new_emails
        
        except Exception as e:
            self.logger.error(f"获取邮件失败: {e}")
            return []
    
    def forward_email(self, email_data: bytes) -> bool:
        """转发单封邮件"""
        try:
            from email import message_from_bytes
            
            original_email = message_from_bytes(email_data)
            
            # 获取邮件信息
            subject = self._decode_header_value(original_email.get('Subject', 'No Subject'))
            from_addr = original_email.get('From', 'Unknown')
            date = original_email.get('Date', 'Unknown')
            
            # 创建转发邮件
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"[转发] {subject}"
            msg['From'] = self.smtp_user
            msg['To'] = self.forward_to
            msg['X-Original-From'] = from_addr
            msg['X-Original-Date'] = date
            
            # 邮件体
            body = f"""
发件人: {from_addr}
主题: {subject}
日期: {date}
转发时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

===============================
{self._get_email_body(original_email)}
            """
            
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            # 发送邮件
            with smtplib.SMTP_SSL(self.smtp_server, self.smtp_port) as smtp:
                smtp.login(self.smtp_user, self.smtp_password)
                smtp.send_message(msg)
            
            self.logger.info(f"✓ 成功转发: {subject} (来自 {from_addr})")
            return True
        
        except Exception as e:
            self.logger.error(f"✗ 转发邮件失败: {e}")
            return False
    
    def _get_email_body(self, email_message) -> str:
        """提取邮件内容"""
        body = ""
        
        if email_message.is_multipart():
            for part in email_message.walk():
                content_type = part.get_content_type()
                if content_type == 'text/plain':
                    try:
                        body = part.get_payload(decode=True).decode('utf-8')
                    except:
                        body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                    break
                elif content_type == 'text/html' and not body:
                    try:
                        html_body = part.get_payload(decode=True).decode('utf-8')
                        # 简单的 HTML 剥离
                        body = self._strip_html(html_body)
                    except:
                        pass
        else:
            try:
                body = email_message.get_payload(decode=True).decode('utf-8')
            except:
                body = email_message.get_payload(decode=True).decode('utf-8', errors='ignore')
        
        return body[:1000]  # 只取前 1000 字符
    
    @staticmethod
    def _strip_html(html_string: str) -> str:
        """简单的 HTML 标签移除"""
        import re
        clean = re.compile('<.*?>')
        return re.sub(clean, '', html_string)
    
    def run(self):
        """运行转发服务"""
        self.logger.info("=" * 50)
        self.logger.info("Gmail 邮件转发服务已启动")
        self.logger.info(f"Gmail 账号: {self.gmail_email}")
        self.logger.info(f"转发到: {self.forward_to}")
        self.logger.info(f"检查间隔: {self.check_interval} 秒")
        self.logger.info("=" * 50)
        
        retry_count = 0
        max_retries = 5
        
        while True:
            try:
                imap = self.connect_gmail()
                if not imap:
                    raise Exception("无法连接到 Gmail")
                
                # 重置重试计数
                retry_count = 0
                
                # 获取新邮件
                new_emails = self.get_new_emails(imap)
                
                # 转发邮件
                for email_id, email_data in new_emails:
                    if self.forward_email(email_data):
                        self.forwarded_ids.add(email_id)
                        self._save_forwarded_ids()
                
                imap.close()
                imap.logout()
                
                # 等待下一次检查
                self.logger.debug(f"等待 {self.check_interval} 秒后进行下一次检查...")
                time.sleep(self.check_interval)
            
            except Exception as e:
                self.logger.error(f"✗ 服务出错: {e}")
                
                retry_count += 1
                wait_time = min(30 * retry_count, 300)  # 最多等待 5 分钟
                
                if retry_count >= max_retries:
                    self.logger.error(f"重试 {max_retries} 次后仍失败，等待 {wait_time} 秒...")
                else:
                    self.logger.info(f"将在 {wait_time} 秒后重试...")
                
                time.sleep(wait_time)


def main():
    """主函数"""
    # 加载配置
    config = ConfigManager.load_config()
    
    # 设置日志
    logger = Logger.setup_logger('GmailForwarder')
    
    # 创建转发器
    forwarder = GmailForwarderAdvanced(config, logger)
    
    # 运行服务
    try:
        forwarder.run()
    except KeyboardInterrupt:
        logger.info("\n服务已停止")
        sys.exit(0)


if __name__ == '__main__':
    main()