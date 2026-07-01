#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gmail 邮件转发系统
自动检查 Gmail 收件箱，并将邮件转发到指定的邮箱地址
"""

import imaplib
import smtplib
import time
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import List, Tuple
import json
from pathlib import Path
from datetime import datetime

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('gmail_forwarder.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class GmailForwarder:
    """Gmail 邮件转发器"""
    
    def __init__(self, gmail_address: str, gmail_password: str, 
                 forward_to: str, target_smtp_server: str, 
                 target_smtp_port: int, target_smtp_user: str, 
                 target_smtp_password: str):
        """
        初始化转发器
        
        Args:
            gmail_address: Gmail 邮箱地址
            gmail_password: Gmail 应用密码（需要启用 2FA）
            forward_to: 转发目标邮箱
            target_smtp_server: 目标邮箱的 SMTP 服务器
            target_smtp_port: 目标邮箱的 SMTP 端口
            target_smtp_user: 目标邮箱用户名
            target_smtp_password: 目标邮箱密码
        """
        self.gmail_address = gmail_address
        self.gmail_password = gmail_password
        self.forward_to = forward_to
        self.target_smtp_server = target_smtp_server
        self.target_smtp_port = target_smtp_port
        self.target_smtp_user = target_smtp_user
        self.target_smtp_password = target_smtp_password
        
        # 已转发邮件记录
        self.forwarded_file = Path('forwarded_emails.json')
        self.forwarded_ids = self._load_forwarded_ids()
    
    def _load_forwarded_ids(self) -> set:
        """加载已转发的邮件 ID"""
        if self.forwarded_file.exists():
            try:
                with open(self.forwarded_file, 'r') as f:
                    data = json.load(f)
                    return set(data.get('forwarded_ids', []))
            except Exception as e:
                logger.warning(f"无法读取已转发邮件记录: {e}")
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
            logger.error(f"无法保存已转发邮件记录: {e}")
    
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
    
    def connect_gmail(self) -> imaplib.IMAP4_SSL:
        """连接到 Gmail IMAP 服务器"""
        try:
            imap = imaplib.IMAP4_SSL('imap.gmail.com', 993)
            imap.login(self.gmail_address, self.gmail_password)
            logger.info(f"成功连接到 Gmail: {self.gmail_address}")
            return imap
        except Exception as e:
            logger.error(f"连接 Gmail 失败: {e}")
            raise
    
    def get_new_emails(self, imap: imaplib.IMAP4_SSL) -> List[Tuple[str, bytes]]:
        """获取未转发的新邮件"""
        try:
            imap.select('INBOX')
            status, messages = imap.search(None, 'ALL')
            
            if status != 'OK':
                logger.warning("无法搜索邮件")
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
            
            logger.info(f"找到 {len(new_emails)} 封新邮件")
            return new_emails
        
        except Exception as e:
            logger.error(f"获取邮件失败: {e}")
            return []
    
    def forward_email(self, email_data: bytes) -> bool:
        """转发单封邮件"""
        try:
            from email import message_from_bytes
            
            original_email = message_from_bytes(email_data)
            
            # 获取邮件信息
            subject = self._decode_header_value(original_email.get('Subject', 'No Subject'))
            from_addr = original_email.get('From', 'Unknown')
            
            # 创建转发邮件
            msg = MIMEMultipart()
            msg['Subject'] = f"[Gmail 转发] {subject}"
            msg['From'] = self.target_smtp_user
            msg['To'] = self.forward_to
            msg['X-Original-From'] = from_addr
            
            # 邮件体
            body = f"""
原始发件人: {from_addr}
原始主题: {subject}
转发时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

------- 原始邮件内容 -------

{self._get_email_body(original_email)}
            """
            
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            # 发送邮件
            with smtplib.SMTP_SSL(self.target_smtp_server, self.target_smtp_port) as smtp:
                smtp.login(self.target_smtp_user, self.target_smtp_password)
                smtp.send_message(msg)
            
            logger.info(f"成功转发邮件: {subject}")
            return True
        
        except Exception as e:
            logger.error(f"转发邮件失败: {e}")
            return False
    
    def _get_email_body(self, email_message) -> str:
        """提取邮件内容"""
        body = ""
        
        if email_message.is_multipart():
            for part in email_message.walk():
                if part.get_content_type() == 'text/plain':
                    try:
                        body += part.get_payload(decode=True).decode('utf-8')
                    except:
                        body += part.get_payload(decode=True).decode('utf-8', errors='ignore')
                    break
        else:
            try:
                body = email_message.get_payload(decode=True).decode('utf-8')
            except:
                body = email_message.get_payload(decode=True).decode('utf-8', errors='ignore')
        
        return body[:500]  # 只取前 500 字符
    
    def run(self, check_interval: int = 300):
        """
        运行转发服务
        
        Args:
            check_interval: 检查间隔（秒），默认 5 分钟
        """
        logger.info(f"开始 Gmail 转发服务，检查间隔: {check_interval} 秒")
        
        while True:
            try:
                imap = self.connect_gmail()
                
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
                logger.info(f"等待 {check_interval} 秒后进行下一次检查...")
                time.sleep(check_interval)
            
            except Exception as e:
                logger.error(f"转发服务出错: {e}")
                logger.info("30 秒后重新连接...")
                time.sleep(30)


def main():
    """主函数"""
    # 配置信息 - 请替换为实际值
    config = {
        # Gmail 配置
        'gmail_address': 'your_email@gmail.com',
        'gmail_password': 'your_app_password',  # 16 位应用密码
        
        # 转发目标（以 QQ 邮箱为例）
        'forward_to': 'your_qq@qq.com',
        'target_smtp_server': 'smtp.qq.com',
        'target_smtp_port': 465,
        'target_smtp_user': 'your_qq@qq.com',
        'target_smtp_password': 'qq_smtp_password',  # 授权码
    }
    
    # 创建并运行转发器
    forwarder = GmailForwarder(
        gmail_address=config['gmail_address'],
        gmail_password=config['gmail_password'],
        forward_to=config['forward_to'],
        target_smtp_server=config['target_smtp_server'],
        target_smtp_port=config['target_smtp_port'],
        target_smtp_user=config['target_smtp_user'],
        target_smtp_password=config['target_smtp_password']
    )
    
    # 启动转发服务（每 5 分钟检查一次）
    forwarder.run(check_interval=300)


if __name__ == '__main__':
    main()