import uuid
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from app.models import Product
from app.services import move_stock


class Command(BaseCommand):
    help = "빈 데모 계정에 시연 데이터를 한 번 생성합니다. 기존 계정/재고는 덮어쓰지 않습니다."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo")
        parser.add_argument("--password", required=True)

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        if User.objects.filter(username=options["username"]).exists():
            raise CommandError("이미 존재하는 계정입니다. 새 데모 계정 이름을 지정해 주세요.")
        user = User.objects.create_user(username=options["username"], password=options["password"])
        for name, price, qty, location in [
            ("USB-C 허브", 35000, 25, "A-01"), ("무선 마우스", 22000, 12, "A-02"),
            ("랜 케이블 3m", 4500, 4, "B-01"), ("노트북 거치대", 28000, 8, "B-02"),
            ("키보드", 49000, 18, "C-01"), ("모니터 암", 65000, 3, "C-02")]:
            p = Product.objects.create(owner=user, name=name, price=price, location=location)
            move_stock(user=user, product_id=p.pk, kind="IN", quantity=qty + 2,
                reason="초기 시연 재고 입고", reference="DEMO-IN", request_id=uuid.uuid4())
            move_stock(user=user, product_id=p.pk, kind="OUT", quantity=2,
                reason="시연 주문 출고", reference="DEMO-OUT", request_id=uuid.uuid4())
        self.stdout.write(self.style.SUCCESS("시연 상품 6개 및 입출고 12건을 생성했습니다."))
