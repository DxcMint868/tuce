"""Reviewed visual index: physical PDF pages, normalized crop rectangles and source captions.

Figures are context for readers, not inputs to extraction or comparison.
"""

# The document hash, not the operator name, identifies the reviewed edition.
FIGURES = {
    "dc6bb45f8f87ac183a7c323849f7b7e5663de8d616ab1c94e3b98f6c077eae93": [
        dict(kind="map", page=139, rect=[.20, .367, .65, .349],
             caption="Hình 1.24. Vị trí thực hiện dự án tại khu đất số 1"),
        dict(kind="process", page=21, rect=[.095, .067, .825, .385],
             products=("headphones", "tai nghe"),
             caption="Hình 1.2. Quy trình gia công tai nghe, cấu kiện âm thanh"),
    ],
    "e1631265dfacb64f6ae431618d6c947a92e34a72112a3dbc56c3d03d42f1c0fd": [
        dict(kind="map", page=48, rect=[.14, .166, .77, .35],
             caption="Hình 11: Vị trí thực hiện dự án"),
        dict(kind="process", page=14, rect=[.17, .082, .815, .651],
             products=("microphone", "microphones"),
             caption="Hình 1: Sơ đồ mô tả quy trình công nghệ sản xuất Micro của Dự án"),
    ],
    "e016b70fdc6dec165c55afc1232ea65526d4f6419604cafca944703efa7024ab": [
        dict(kind="process", page=21, rect=[.072, .09, .91, .805],
             products=("footwear", "shoes", "giày dép"),
             caption="Hình 2. Sơ đồ quy trình công nghệ sản xuất của Nhà máy"),
    ],
}


def figures(document, product):
    return [figure for figure in FIGURES.get(document.get("digest"), ())
            if "products" not in figure or product.strip().casefold() in figure["products"]]
