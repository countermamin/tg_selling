"""
VPN Panel API Client
Handles all interactions with the VPN panel API
"""
import structlog
import ssl
import aiohttp
from aiohttp import ClientSession
from typing import Optional, Dict, Any, Tuple
from config_reader import VpnPanelConfig

logger = structlog.get_logger()

# Disable SSL verification for self-signed certificates
ssl_context = ssl.create_default_context()
ssl_context.check_hostname = False
ssl_context.verify_mode = ssl.CERT_NONE


class VpnApiClient:
    """Client for VPN Panel API"""
    
    def __init__(self, config: VpnPanelConfig):
        self.base_url = config.base_url
        self.api_key = config.api_key.get_secret_value()
        self.headers = {
            "accept": "application/json",
            "Authorization": self.api_key,
            "Content-Type": "application/json"
        }
    
    async def create_user(
        self,
        username: str,
        password: str,
        expiration_days: int,
        traffic_limit: int = 0,
        unlimited: bool = False
    ) -> Dict[str, Any]:
        """
        Create a new VPN user
        
        Args:
            username: VPN username
            password: VPN password
            expiration_days: Subscription days (0 for unlimited trial)
            traffic_limit: Traffic limit in GB (0 for unlimited)
            unlimited: Whether user has unlimited traffic
            
        Returns:
            Response from API
        """
        url = f"{self.base_url}/users/"
        
        payload = {
            "username": username,
            "password": password,
            "expiration_days": expiration_days,
            "traffic_limit": traffic_limit,
            "unlimited": unlimited
        }
        
        async with ClientSession(connector=aiohttp.TCPConnector(ssl=ssl_context)) as session:
            async with session.post(url, headers=self.headers, json=payload) as response:
                if response.status == 200 or response.status == 201:
                    data = await response.json()
                    await logger.ainfo("VPN user created", username=username, days=expiration_days)
                    return data
                else:
                    error_text = await response.text()
                    await logger.aerror("Failed to create VPN user", status=response.status, error=error_text)
                    raise Exception(f"Failed to create VPN user: {error_text}")
    
    async def get_user_uri(self, username: str) -> Dict[str, Any]:
        """
        Get VPN configuration URIs for user
        
        Args:
            username: VPN username
            
        Returns:
            Dict with ipv4 and normal_sub
        """
        url = f"{self.base_url}/users/{username}/uri"
        
        async with ClientSession(connector=aiohttp.TCPConnector(ssl=ssl_context)) as session:
            async with session.get(url, headers=self.headers) as response:
                if response.status == 200:
                    data = await response.json()
                    await logger.ainfo("Got VPN config", username=username)
                    return data
                else:
                    error_text = await response.text()
                    await logger.aerror("Failed to get VPN config", status=response.status, error=error_text)
                    raise Exception(f"Failed to get VPN config: {error_text}")
    
    async def get_user_details(self, username: str) -> Dict[str, Any]:
        """
        Get user details
        
        Args:
            username: VPN username
            
        Returns:
            User details or None if not found
        """
        url = f"{self.base_url}/users/{username}"
        
        async with ClientSession(connector=aiohttp.TCPConnector(ssl=ssl_context)) as session:
            try:
                async with session.get(url, headers=self.headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        await logger.ainfo("Got user details", username=username)
                        return data
                    elif response.status == 404 or response.status == 500:
                        # User not found or deleted
                        error_text = await response.text()
                        if "not found" in error_text.lower() or "User" not in error_text:
                            await logger.ainfo("User not found", username=username, status=response.status)
                            return None
                        await logger.aerror("Failed to get user details", status=response.status, error=error_text)
                        return None
                    else:
                        error_text = await response.text()
                        await logger.aerror("Failed to get user details", status=response.status, error=error_text)
                        return None
            except Exception as e:
                await logger.aerror("Error getting user details", username=username, error=str(e))
                return None
    
    async def edit_user(
        self,
        username: str,
        new_expiration_days: int,
        new_traffic_limit: int = 0,
        renew_password: bool = False,
        blocked: bool = False,
        unlimited_ip: bool = False
    ) -> Dict[str, Any]:
        """
        Edit existing VPN user
        
        Args:
            username: Current VPN username
            new_expiration_days: New expiration days
            new_traffic_limit: New traffic limit in GB (0 for unlimited)
            renew_password: Whether to generate new password
            blocked: Whether user is blocked
            unlimited_ip: Whether user has unlimited IPs
            
        Returns:
            Response from API
        """
        url = f"{self.base_url}/users/{username}"
        
        payload = {
            "new_expiration_days": new_expiration_days,
            "new_traffic_limit": new_traffic_limit,
            "renew_password": renew_password,
            "blocked": blocked,
            "unlimited_ip": unlimited_ip
        }
        
        async with ClientSession(connector=aiohttp.TCPConnector(ssl=ssl_context)) as session:
            async with session.patch(url, headers=self.headers, json=payload) as response:
                if response.status == 200 or response.status == 201:
                    data = await response.json()
                    await logger.ainfo("VPN user edited", username=username, days=new_expiration_days)
                    return data
                else:
                    error_text = await response.text()
                    await logger.aerror("Failed to edit VPN user", status=response.status, error=error_text)
                    raise Exception(f"Failed to edit VPN user: {error_text}")

