from django import forms
from .models import Product, StockMovement


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "price", "location", "reorder_point", "image", "description"]
        labels = {"name": "상품명", "price": "단가", "location": "보관 위치",
                  "reorder_point": "안전재고 기준", "image": "이미지", "description": "설명"}

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and image.size > 2 * 1024 * 1024:
            raise forms.ValidationError("이미지는 2MB 이하로 등록해 주세요.")
        return image


class MovementForm(forms.Form):
    kind = forms.ChoiceField(label="처리 유형", choices=StockMovement.Kind.choices)
    quantity = forms.IntegerField(label="수량", help_text="입출고는 양수, 권한자 실사 조정은 증감량(예: -2 또는 3)을 입력합니다.")
    reason = forms.CharField(label="처리 사유", max_length=200)
    reference = forms.CharField(label="전표·참조 번호", max_length=80, required=False)
    request_id = forms.UUIDField(widget=forms.HiddenInput)

    def clean(self):
        data = super().clean()
        quantity = data.get("quantity")
        if quantity is not None and (quantity == 0 or (data.get("kind") != "ADJUST" and quantity < 0)):
            self.add_error("quantity", "입출고는 양수, 실사 조정은 0 이외의 증감량을 입력해 주세요.")
        return data

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        if not user.has_perm("app.adjust_stock"):
            self.fields["kind"].choices = [c for c in StockMovement.Kind.choices if c[0] != "ADJUST"]
