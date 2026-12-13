"""电径 · 车载补能绕行推荐。按命令和资源名称注册业务入口。"""
from domain import locate_handler
from domain import decode_handler
from domain import travel_handler
from domain import guide_handler
from domain import navigate_handler

ACTIONS = {
    'locate': locate_handler,
    'decode': decode_handler,
    'travel': travel_handler,
    'guide': guide_handler,
    'navigate': navigate_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '电径 · 车载补能绕行推荐'
