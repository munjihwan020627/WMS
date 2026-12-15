from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Create WMS permission groups. Existing groups are never overwritten."

    @transaction.atomic
    def handle(self, **options):
        roles = {
            "WMS 창고책임자": ["manage_all_stock", "adjust_stock"],
            "WMS 반출승인자": ["export_history"],
            "WMS 보안담당자": ["view_securityevent"],
        }
        for name, codes in roles.items():
            group, created = Group.objects.get_or_create(name=name)
            perms = Permission.objects.filter(content_type__app_label="app", codename__in=codes)
            if perms.count() != len(codes):
                raise CommandError("먼저 migrate를 실행하세요.")
            if created:
                group.permissions.set(perms)
            elif set(group.permissions.all()) != set(perms):
                raise CommandError(f"{name} 권한이 기본안과 다릅니다. 관리자 화면에서 검토하세요.")
            self.stdout.write(name)
