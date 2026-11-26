"""스팟 찾기 요청 및 응답"""

from typing import Literal

from pydantic import BaseModel, Field

CategoryCode = Literal["sight", "activity", "shopping", "restaurant", "cafe", "etc"]


class Category(BaseModel):
    code: CategoryCode = Field(description="코드에서 쓰는 값. DB와 같다")
    name_ko: str = Field(description="화면에 보이는 이름")
