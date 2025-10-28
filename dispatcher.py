from aiogram import Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from fluent_loader import get_fluent_localization
from middlewares import L10nMiddleware

# init locale
locale = get_fluent_localization()

# init dispatcher with FSM storage
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Apply middlewares
dp.message.outer_middleware(L10nMiddleware(locale))
dp.pre_checkout_query.outer_middleware(L10nMiddleware(locale))
dp.callback_query.outer_middleware(L10nMiddleware(locale))
