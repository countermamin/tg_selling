from dispatcher import dp

from . import admin_actions, group_events, vpn_subscription

# Include required routers
# ВАЖНО: vpn_subscription.router должен быть ПЕРВЫМ, чтобы его /start перехватывал команду
dp.include_router(vpn_subscription.router)
dp.include_router(admin_actions.router)
dp.include_router(group_events.router)
# personal_actions отключен - используется VPN подписка вместо donation
