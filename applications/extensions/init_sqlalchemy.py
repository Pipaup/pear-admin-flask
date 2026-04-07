import datetime
import os

from flask import Flask, request
from flask_sqlalchemy import SQLAlchemy
from flask_sqlalchemy.query import Query as BaseQuery
from flask_marshmallow import Marshmallow
from marshmallow import fields
from marshmallow.validate import (
    URL, Email, Range, Length, Equal, Regexp,
    Predicate, NoneOf, OneOf, ContainsOnly
)
from sqlalchemy.inspection import inspect
from sqlalchemy import text

URL.default_message = '无效的链接'
Email.default_message = '无效的邮箱地址'
Range.message_min = '不能小于{min}'
Range.message_max = '不能小于{max}'
Range.message_all = '不能超过{min}和{max}这个范围'
Length.message_min = '长度不得小于{min}位'
Length.message_max = '长度不得大于{max}位'
Length.message_all = '长度不能超过{min}和{max}这个范围'
Length.message_equal = '长度必须等于{equal}位'
Equal.default_message = '必须等于{other}'
Regexp.default_message = '非法输入'
Predicate.default_message = '非法输入'
NoneOf.default_message = '非法输入'
OneOf.default_message = '无效的选择'
ContainsOnly.default_message = '一个或多个无效的选择'

fields.Field.default_error_messages = {
    "required": "缺少必要数据",
    "null": "数据不能为空",
    "validator_failed": "非法数据",
}

fields.Str.default_error_messages = {
    'invalid': "不是合法文本"
}

fields.Int.default_error_messages = {
    "invalid": "不是合法整数"
}

fields.Number.default_error_messages = {
    "invalid": "不是合法数字"
}

fields.Boolean.default_error_messages = {
    "invalid": "不是合法布尔值"
}


class Query(BaseQuery):
    def soft_delete(self):
        return self.update({"delete_at": datetime.datetime.now()})

    def logic_all(self):
        return self.filter_by(delete_at=None).all()

    def all_json(self, schema: Marshmallow().Schema):
        return schema(many=True).dump(self.all())

    def _add_order_by_if_needed(self):
        """
        SQL Server 兼容性修复：自动添加 ORDER BY 子句
        
        SQL Server 在使用 OFFSET...FETCH 分页时强制要求必须有 ORDER BY，
        否则会抛出 "MSSQL requires an order_by when using an OFFSET" 错误。
        
        此方法会智能检测查询类型并自动添加合适的排序：
        1. 如果查询已有 ORDER BY，则不做任何修改
        2. 如果查询的是实体模型（如 User.query），使用主键排序
        3. 如果查询的是具体列（如 query(User.id, User.name)），使用第一列排序
        4. 其他复杂情况，使用 text('1') 按第一列排序作为终极回退
        """
        # 检查是否已有 ORDER BY 子句
        if getattr(self, '_order_by', None) in (False, None, ()):
            order_col = None
            try:
                # 遍历查询的列描述信息
                for desc in self.column_descriptions:
                    expr = desc.get('expr')
                    type_ = desc.get('type')

                    # 场景A: 查询的是实体模型，提取主键作为排序列
                    if hasattr(type_, '__mapper__'):
                        order_col = inspect(type_).primary_key[0]
                        break
                    # 场景B: 查询的是具体列，使用该列作为排序列
                    elif hasattr(expr, 'parent') and hasattr(expr, 'key'):
                        order_col = expr
                        break

                # 根据检测结果添加排序
                if order_col is not None:
                    return self.order_by(order_col)
                else:
                    # 终极回退：按第一列排序
                    return self.order_by(text('1'))
            except Exception:
                # 异常情况也使用终极回退
                return self.order_by(text('1'))
        return self

    def layui_paginate(self, page=None, limit=None):
        """
        Layui 风格分页方法
        
        参数:
            page: 页码，默认从请求参数获取
            limit: 每页条数，默认从请求参数获取
        
        返回:
            Pagination 对象
        """
        if page is None:
            page = request.args.get('page', type=int)
        if limit is None:
            limit = request.args.get('limit', type=int)

        # SQL Server 兼容：确保有 ORDER BY
        self = self._add_order_by_if_needed()

        return self.paginate(page=page,
                             per_page=limit,
                             error_out=False
                             )

    def layui_paginate_json(self, schema, page=None, limit=None):
        """
        Layui 风格分页方法（返回 JSON 格式）
        
        参数:
            schema: Marshmallow Schema 用于序列化
            page: 页码
            limit: 每页条数
        
        返回:
            (序列化后的数据, 总数, 当前页, 每页条数)
        """
        if page is None:
            page = request.args.get('page', 1, type=int)
        if limit is None:
            limit = request.args.get('limit', 10, type=int)

        # SQL Server 兼容：确保有 ORDER BY
        self = self._add_order_by_if_needed()

        _res = self.paginate(
            page=page,
            per_page=limit,
            error_out=False
        )
        return schema(many=True).dump(_res.items), _res.total, _res.page, _res.per_page

    def layui_paginate_db_json(self, page=None, limit=None):
        """
        Layui 风格分页方法（直接返回数据库字典格式）
        
        与 layui_paginate_json 的区别：
        - 不使用 Marshmallow Schema 序列化
        - 直接将查询结果转换为字典列表
        
        参数:
            page: 页码
            limit: 每页条数
        
        返回:
            (字典列表数据, 总数, 当前页, 每页条数)
        """
        if page is None:
            page = request.args.get('page', 1, type=int)
        if limit is None:
            limit = request.args.get('limit', 10, type=int)

        # SQL Server 兼容：确保有 ORDER BY
        self = self._add_order_by_if_needed()

        _res = self.paginate(
            page=page,
            per_page=limit,
            error_out=False
        )

        # 获取查询的列名列表
        column_names = [col["name"] for col in self.column_descriptions]
        data = []
        for row in _res.items:
            # 如果返回的是元组（多列查询），转换为字典
            if isinstance(row, tuple):
                data.append(dict(zip(column_names, row)))
            else:
                # 如果返回的是实体对象，直接添加
                data.append(row)

        return data, _res.total, _res.page, _res.per_page


db = SQLAlchemy(query_class=Query)
ma = Marshmallow()


def init_databases(app: Flask):
    """
    初始化数据库连接
    
    参数:
        app: Flask 应用实例
    """
    db.init_app(app)
    ma.init_app(app)
    # 仅在 Werkzeug 主进程中检测数据库连接
    if os.environ.get('WERKZEUG_RUN_MAIN') == 'true':
        with app.app_context():
            try:
                db.engine.connect()
            except Exception as e:
                exit(f"数据库连接失败: {e}")
