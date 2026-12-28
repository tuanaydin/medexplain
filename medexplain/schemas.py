"""Modelden istenen yapılandırılmış çıktıların şemaları.

Promptlar Türkçe olduğu için model alanları Türkçe adlarıyla (alias) görür. Kod İngilizce adları kullanır.
Niyet ve bölüm değerleri de promptun parçasıdır, bu yüzden Türkçedir.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .sectioning import SECTIONS

Section = Literal[tuple(SECTIONS)]  # type: ignore[valid-type]


class _ModelOutput(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class Routing(_ModelOutput):
    intent: Literal["bilgi", "kisisel_karar", "acil", "kapsam_disi"] = Field(alias="niyet", description="Sorunun türü")
    search_terms: list[str] = Field(alias="arama_terimleri", description="Talimatta aranacak 2-6 Türkçe terim")
    sections: list[Section] = Field(alias="bolumler", description="Cevabın bulunabileceği en fazla 3 bölüm")


class Statement(_ModelOutput):
    explanation: str = Field(alias="aciklama", description="Sade Türkçe tek cümlelik açıklama")
    source_id: str = Field(alias="kaynak_id", description="Dayandığı parçanın kimliği")
    quote: str = Field(alias="alinti", description="Parçadan harfi harfine kopyalanmış kısa alıntı")


class Answer(_ModelOutput):
    found: bool = Field(alias="bulundu", description="Verilen parçalar soruyu cevaplıyor mu")
    summary: str = Field(alias="ozet", description="En fazla iki cümlelik sade özet")
    statements: list[Statement] = Field(alias="maddeler")
    doctor_questions: list[str] = Field(
        alias="doktora_sorular", description="Doktora veya eczacıya sorulabilecek 2-3 soru"
    )


class Verdict(_ModelOutput):
    item: str = Field(alias="madde", description="Maddenin köşeli parantez içindeki kimliği")
    consistent: bool = Field(alias="tutarli", description="Açıklama alıntının anlamını koruyor mu")


class Check(_ModelOutput):
    verdicts: list[Verdict] = Field(alias="kararlar")


class PrescribedDrug(_ModelOutput):
    name: str = Field(alias="ad", description="İlacın adı, gücü ve formu hariç")
    strength: str | None = Field(alias="guc", description="Örneğin 500 mg; yazmıyorsa null")
    amount: str | None = Field(alias="miktar", description="Bir seferde alınacak miktar; yazmıyorsa null")
    times_per_day: int | None = Field(alias="gunde_kac", description="Günde kaç kez; yazmıyorsa null")
    times: list[str] = Field(alias="saatler", description="Reçetede açıkça yazan saatler, SS:DD; yoksa boş")
    duration_days: int | None = Field(alias="sure_gun", description="Kaç gün; yazmıyorsa null")


class Prescription(_ModelOutput):
    drugs: list[PrescribedDrug] = Field(alias="ilaclar")
    uncertainties: list[str] = Field(alias="belirsizlikler", description="Çelişkili, okunamayan veya belirsiz noktalar")
