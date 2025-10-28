from enum import StrEnum, auto
from functools import lru_cache
from os import environ
from tomllib import load
from typing import Type, TypeVar
import re
from pydantic import BaseModel, SecretStr, field_validator

ConfigType = TypeVar("ConfigType", bound=BaseModel)


class LogRenderer(StrEnum):
    JSON = auto()
    CONSOLE = auto()


class BotConfig(BaseModel):
    token: SecretStr
    owners: list
    support_contact: str


class VpnPanelConfig(BaseModel):
    base_url: str
    api_key: SecretStr


class LogConfig(BaseModel):
    show_datetime: bool
    datetime_format: str
    show_debug_logs: bool
    time_in_utc: bool
    use_colors_in_console: bool
    renderer: LogRenderer

    @field_validator("renderer", mode="before")
    @classmethod
    def log_renderer_to_lower(cls, v: str):
        return v.lower()


class Config(BaseModel):
    bot: BotConfig


def _replace_env_vars(data: dict) -> dict:
    """
    Рекурсивно проходит по словарю конфигурации и заменяет ${VAR_NAME}
    на значение переменной окружения, если она существует.
    """
    env_pattern = re.compile(r"\$\{([^}]+)\}")

    def replace_value(value):
        if isinstance(value, str):
            match = env_pattern.search(value)
            if match:
                var_name = match.group(1)
                return environ.get(var_name, value)
            return value
        elif isinstance(value, dict):
            return {k: replace_value(v) for k, v in value.items()}
        elif isinstance(value, list):
            return [replace_value(v) for v in value]
        else:
            return value

    return replace_value(data)


@lru_cache
def parse_config_file() -> dict:
    file_path = environ.get("CONFIG_FILE_PATH", "config.toml")

    with open(file_path, "rb") as file:
        config_data = load(file)

    # Подставляем значения из окружения
    return _replace_env_vars(config_data)


@lru_cache
def get_config(model: Type[ConfigType], root_key: str) -> ConfigType:
    config_dict = parse_config_file()
    if root_key not in config_dict:
        raise ValueError(f"Key {root_key} not found")
    return model.model_validate(config_dict[root_key])




# from enum import StrEnum, auto
# from functools import lru_cache
# from os import environ
# from tomllib import load
# from typing import Type, TypeVar
#
# from pydantic import BaseModel, SecretStr, field_validator
#
# ConfigType = TypeVar("ConfigType", bound=BaseModel)
#
#
# class LogRenderer(StrEnum):
#     JSON = auto()
#     CONSOLE = auto()
#
#
# class BotConfig(BaseModel):
#     token: SecretStr
#     owners: list
#     support_contact: str
#
#
# class VpnPanelConfig(BaseModel):
#     base_url: str
#     api_key: SecretStr
#
#
# class LogConfig(BaseModel):
#     show_datetime: bool
#     datetime_format: str
#     show_debug_logs: bool
#     time_in_utc: bool
#     use_colors_in_console: bool
#     renderer: LogRenderer
#
#     @field_validator('renderer', mode="before")
#     @classmethod
#     def log_renderer_to_lower(cls, v: str):
#         return v.lower()
#
#
# class Config(BaseModel):
#     bot: BotConfig
#
#
# @lru_cache
# def parse_config_file() -> dict:
#     # Check if there's ENV variable that overrides config file path
#     if environ.get('CONFIG_FILE_PATH') is not None:
#         file_path = environ.get('CONFIG_FILE_PATH') # overriden config file name
#     else:
#         file_path = "config.toml" # default config file name
#
#     if file_path is None:
#         error = "Could not find settings file"
#         raise ValueError(error)
#     # Parse config as TOML
#     with open(file_path, "rb") as file:
#         config_data = load(file)
#     return config_data
#
#
# @lru_cache
# def get_config(model: Type[ConfigType], root_key: str) -> ConfigType:
#     config_dict = parse_config_file()
#     if root_key not in config_dict:
#         error = f"Key {root_key} not found"
#         raise ValueError(error)
#     return model.model_validate(config_dict[root_key])
