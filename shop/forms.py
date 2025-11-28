from django import forms
from .models import ContactMessage

class ContactForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "message"]

class OrderForm(forms.Form):
    name = forms.CharField(label="Имя", max_length=100)
    phone = forms.CharField(label="Телефон", max_length=50)
    email = forms.EmailField(label="Email (необязательно)", required=False)
    comment = forms.CharField(
        label="Комментарий",
        widget=forms.Textarea,
        required=False
    )
