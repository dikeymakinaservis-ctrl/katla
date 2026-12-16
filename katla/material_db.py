"""Katla - Material Cost Database.

Malzeme fiyatlari, tedarikciler, stok takibi, fiyat gecmisi.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum
from datetime import datetime
from pathlib import Path
import json
import uuid
from typing import Any


class MaterialCategory(Enum):
    STEEL_MILD = "steel_mild"           # Yumusak celik
    STEEL_HIGH = "steel_high"           # Yuksek mukavemet
    STAINLESS = "stainless"             # Paslanmaz
    ALUMINUM = "aluminum"               # Aluminyum
    COPPER_ALLOY = "copper_alloy"       # Bakir alaysimleri
    TITANIUM = "titanium"               # Titanyum
    SPECIAL = "special"                 # Ozel alaysimler


class SupplierType(Enum):
    MILL = "mill"                       # Fabrikadan dogrudan
    DISTRIBUTOR = "distributor"         # Dagitici
    STOCKIST = "stockist"               # Stokcu
    ONLINE = "online"                   # Online market
    LOCAL = "local"                     # Yerli uretici


class PriceUnit(Enum):
    KG = "kg"           # TL/kg
    TON = "ton"         # TL/ton
    SHEET = "sheet"     # TL/levha
    METER = "meter"     # TL/m (profil icin)


def default_k_offset(category: MaterialCategory) -> float:
    """Kategoriye gore varsayilan K faktoru ofseti."""
    return {
        MaterialCategory.STAINLESS: 0.02,
        MaterialCategory.ALUMINUM: -0.01,
        MaterialCategory.COPPER_ALLOY: -0.02,
        MaterialCategory.STEEL_HIGH: 0.03,
    }.get(category, 0.0)


@dataclass
class MaterialGrade:
    """Malzeme nuans (grade)."""
    code: str                    # Ornek: "S235JR", "1.4301", "5754"
    name: str                    # Gorunen ad
    category: MaterialCategory
    standards: list[str] = field(default_factory=list)  # EN, ASTM, DIN, JIS
    equivalents: list[str] = field(default_factory=list)  # Karsiliklari
    density: float = 7850.0      # kg/m^3
    # Mekanik ozellikler
    tensile_strength: float = 0.0    # MPa (sigma_b)
    yield_strength: float = 0.0      # MPa (sigma_y)
    elastic_modulus: float = 0.0     # GPa (E)
    k_offset: float = 0.0            # K faktoru ofseti
    elongation: float = 0.0          # % (A)
    hardness_brinell: float = 0.0    # HB
    # Termik
    thermal_conductivity: float = 0.0    # W/mK
    thermal_expansion: float = 0.0       # 10^-6/K
    # Kimyasal (ornek)
    composition: dict[str, float] = field(default_factory=dict)  # % elementler


@dataclass
class Supplier:
    """Tedarikci."""
    id: str
    name: str
    type: SupplierType
    contact_person: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    city: str = ""
    country: str = "Turkiye"
    website: str = ""
    payment_terms: str = ""  # Ornek: "30 gun vadeli", "Peşin"
    delivery_time_days: int = 7
    min_order_kg: float = 0.0
    rating: float = 5.0  # 1-5
    notes: str = ""
    is_preferred: bool = False
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class PriceEntry:
    """Fiyat kaydi."""
    id: str
    material_grade: str      # MaterialGrade.code
    thickness_min: float = 0.0  # mm
    thickness_max: float = 0.0  # mm
    width_min: float = 0.0      # mm
    width_max: float = 0.0      # mm
    supplier_id: str = ""
    price: float = 0.0          # Birim fiyat
    unit: PriceUnit = PriceUnit.KG
    currency: str = "TL"
    valid_from: str = field(default_factory=lambda: datetime.now().isoformat())
    valid_to: str = ""
    min_order_kg: float = 0.0
    delivery_time_days: int = 0
    notes: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class StockItem:
    """Stok kalemi."""
    id: str
    material_grade: str
    thickness: float
    width: float
    length: float
    weight_kg: float
    quantity: int = 1
    location: str = ""  # Raf/bolum
    supplier_id: str = ""
    purchase_price: float = 0.0  # TL/kg
    purchase_date: str = ""
    batch_number: str = ""
    heat_number: str = ""  # Dokum numarasi
    certificate: bool = False  # 3.1 / 2.2 sertifikasi var mi?
    reserved: bool = False
    reserved_for: str = ""  # Job/Proje ID
    notes: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class PurchaseOrder:
    """Satinalma siparisi."""
    id: str
    supplier_id: str
    items: list[dict] = field(default_factory=list)  # material, kg, price, delivery_date
    status: str = "draft"  # draft, sent, confirmed, partial, received, cancelled
    order_date: str = field(default_factory=lambda: datetime.now().isoformat())
    expected_date: str = ""
    total_kg: float = 0.0
    total_cost: float = 0.0
    notes: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


# ---------------------------------------------------------------------------
# Veritabani Yoneticisi
# ---------------------------------------------------------------------------

class MaterialDatabase:
    """Malzeme veritabani (JSON dosya tabanli)."""

    def __init__(self, path: Path = None):
        if path is None:
            # Test ortaminda izin hatasi olmamasi icin gecici dizin kullan
            try:
                path = Path.home() / ".katla" / "materials.json"
                path.parent.mkdir(parents=True, exist_ok=True)
            except PermissionError:
                import tempfile
                path = Path(tempfile.gettempdir()) / "katla_materials.json"
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)

        self.grades: dict[str, MaterialGrade] = {}
        self.suppliers: dict[str, Supplier] = {}
        self.prices: dict[str, PriceEntry] = {}
        self.stock: dict[str, StockItem] = {}
        self.purchase_orders: dict[str, PurchaseOrder] = {}

        self.load()
        self._seed_default_grades()

    def load(self):
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                for k, v in data.get("grades", {}).items():
                    veri = dict(v)
                    if isinstance(veri.get("category"), str):
                        try:
                            veri["category"] = MaterialCategory(veri["category"])
                        except ValueError:
                            veri["category"] = MaterialCategory.SPECIAL
                    if "k_offset" not in veri:
                        veri["k_offset"] = default_k_offset(veri["category"])
                    self.grades[k] = MaterialGrade(**veri)
                for k, v in data.get("suppliers", {}).items():
                    veri = dict(v)
                    if isinstance(veri.get("type"), str):
                        try:
                            veri["type"] = SupplierType(veri["type"])
                        except ValueError:
                            veri["type"] = SupplierType.LOCAL
                    self.suppliers[k] = Supplier(**veri)
                for k, v in data.get("prices", {}).items():
                    veri = dict(v)
                    if isinstance(veri.get("unit"), str):
                        try:
                            veri["unit"] = PriceUnit(veri["unit"])
                        except ValueError:
                            veri["unit"] = PriceUnit.KG
                    self.prices[k] = PriceEntry(**veri)
                for k, v in data.get("stock", {}).items():
                    self.stock[k] = StockItem(**v)
                for k, v in data.get("purchase_orders", {}).items():
                    self.purchase_orders[k] = PurchaseOrder(**v)
            except Exception:
                pass

    def save(self):
        data = {
            "grades": {k: self._grade_to_dict(v) for k, v in self.grades.items()},
            "suppliers": {k: self._supplier_to_dict(v) for k, v in self.suppliers.items()},
            "prices": {k: self._price_to_dict(v) for k, v in self.prices.items()},
            "stock": {k: self._stock_to_dict(v) for k, v in self.stock.items()},
            "purchase_orders": {k: self._po_to_dict(v) for k, v in self.purchase_orders.items()},
        }
        self.path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def _grade_to_dict(self, g: MaterialGrade) -> dict:
        return {
            "code": g.code, "name": g.name, "category": g.category.value,
            "standards": g.standards, "equivalents": g.equivalents,
            "density": g.density,
            "tensile_strength": g.tensile_strength, "yield_strength": g.yield_strength,
            "elastic_modulus": g.elastic_modulus, "k_offset": g.k_offset,
            "elongation": g.elongation,
            "hardness_brinell": g.hardness_brinell,
            "thermal_conductivity": g.thermal_conductivity,
            "thermal_expansion": g.thermal_expansion,
            "composition": g.composition,
        }

    def _supplier_to_dict(self, s: Supplier) -> dict:
        return {
            "id": s.id, "name": s.name, "type": s.type.value,
            "contact_person": s.contact_person, "phone": s.phone,
            "email": s.email, "address": s.address, "city": s.city,
            "country": s.country, "website": s.website,
            "payment_terms": s.payment_terms, "delivery_time_days": s.delivery_time_days,
            "min_order_kg": s.min_order_kg, "rating": s.rating,
            "notes": s.notes, "is_preferred": s.is_preferred,
            "created_at": s.created_at,
        }

    def _price_to_dict(self, p: PriceEntry) -> dict:
        return {
            "id": p.id, "material_grade": p.material_grade,
            "thickness_min": p.thickness_min, "thickness_max": p.thickness_max,
            "width_min": p.width_min, "width_max": p.width_max,
            "supplier_id": p.supplier_id, "price": p.price,
            "unit": p.unit.value, "currency": p.currency,
            "valid_from": p.valid_from, "valid_to": p.valid_to,
            "min_order_kg": p.min_order_kg, "delivery_time_days": p.delivery_time_days,
            "notes": p.notes, "created_at": p.created_at,
        }

    def _stock_to_dict(self, s: StockItem) -> dict:
        return {
            "id": s.id, "material_grade": s.material_grade,
            "thickness": s.thickness, "width": s.width, "length": s.length,
            "weight_kg": s.weight_kg, "quantity": s.quantity,
            "location": s.location, "supplier_id": s.supplier_id,
            "purchase_price": s.purchase_price, "purchase_date": s.purchase_date,
            "batch_number": s.batch_number, "heat_number": s.heat_number,
            "certificate": s.certificate, "reserved": s.reserved,
            "reserved_for": s.reserved_for, "notes": s.notes,
            "created_at": s.created_at,
        }

    def _po_to_dict(self, p: PurchaseOrder) -> dict:
        return {
            "id": p.id, "supplier_id": p.supplier_id, "items": p.items,
            "status": p.status, "order_date": p.order_date,
            "expected_date": p.expected_date, "total_kg": p.total_kg,
            "total_cost": p.total_cost, "notes": p.notes, "created_at": p.created_at,
        }

    def _seed_default_grades(self):
        """Varsayilan malzeme nuanslari."""
        if self.grades:
            return

        defaults = [
            MaterialGrade(
                code="S235JR", name="S235JR (1.0038)",
                category=MaterialCategory.STEEL_MILD,
                standards=["EN 10025-2", "DIN 17100"],
                equivalents=["St37-2", "ASTM A36", "SS 1311"],
                density=7850.0, tensile_strength=360, yield_strength=235,
                elastic_modulus=210, elongation=26, hardness_brinell=100,
                thermal_conductivity=52, thermal_expansion=12.0,
                composition={"C": 0.17, "Mn": 1.40, "Si": 0.35, "P": 0.035, "S": 0.035},
            ),
            MaterialGrade(
                code="S355J2", name="S355J2 (1.0577)",
                category=MaterialCategory.STEEL_MILD,
                standards=["EN 10025-2"],
                equivalents=["St52-3", "ASTM A572 Gr.50"],
                density=7850.0, tensile_strength=470, yield_strength=355,
                elastic_modulus=210, elongation=22, hardness_brinell=140,
                thermal_conductivity=52, thermal_expansion=12.0,
                composition={"C": 0.20, "Mn": 1.60, "Si": 0.55, "P": 0.030, "S": 0.030},
            ),
            MaterialGrade(
                code="1.4301", name="X5CrNi18-10 (304)",
                category=MaterialCategory.STAINLESS,
                standards=["EN 10088-2", "ASTM A240"],
                equivalents=["304", "SUS304", "1.4301"],
                density=7900.0, tensile_strength=520, yield_strength=210,
                elastic_modulus=200, k_offset=0.02, elongation=45, hardness_brinell=150,
                thermal_conductivity=15, thermal_expansion=17.0,
                composition={"C": 0.07, "Cr": 18.5, "Ni": 9.0, "Mn": 2.0, "Si": 1.0},
            ),
            MaterialGrade(
                code="1.4401", name="X5CrNiMo17-12-2 (316)",
                category=MaterialCategory.STAINLESS,
                standards=["EN 10088-2"],
                equivalents=["316", "SUS316", "1.4401"],
                density=8000.0, tensile_strength=530, yield_strength=220,
                elastic_modulus=200, k_offset=0.02, elongation=40, hardness_brinell=155,
                thermal_conductivity=15, thermal_expansion=16.5,
                composition={"C": 0.07, "Cr": 17.0, "Ni": 11.0, "Mo": 2.2, "Mn": 2.0},
            ),
            MaterialGrade(
                code="5754", name="EN AW-5754 (AlMg3)",
                category=MaterialCategory.ALUMINUM,
                standards=["EN 573-3", "EN 485-2"],
                equivalents=["AlMg3", "AA5754", "3.3535"],
                density=2660.0, tensile_strength=220, yield_strength=80,
                elastic_modulus=70, k_offset=-0.01, elongation=18, hardness_brinell=55,
                thermal_conductivity=130, thermal_expansion=23.0,
                composition={"Mg": 3.1, "Mn": 0.5, "Cr": 0.3, "Fe": 0.4, "Si": 0.4},
            ),
            MaterialGrade(
                code="6061", name="EN AW-6061 (AlMg1SiCu)",
                category=MaterialCategory.ALUMINUM,
                standards=["EN 573-3", "EN 755-2"],
                equivalents=["AlMg1SiCu", "AA6061", "3.3211"],
                density=2700.0, tensile_strength=310, yield_strength=276,
                elastic_modulus=69, k_offset=-0.01, elongation=12, hardness_brinell=95,
                thermal_conductivity=170, thermal_expansion=23.5,
                composition={"Mg": 1.0, "Si": 0.6, "Cu": 0.28, "Cr": 0.2, "Fe": 0.7},
            ),
            MaterialGrade(
                code="HARDOX450", name="Hardox 450",
                category=MaterialCategory.STEEL_HIGH,
                standards=["SSAB Hardox"],
                equivalents=["Weldox 450"],
                density=7850.0, tensile_strength=1400, yield_strength=1200,
                elastic_modulus=210, k_offset=0.03, elongation=10, hardness_brinell=450,
                thermal_conductivity=45, thermal_expansion=12.0,
                composition={"C": 0.23, "Mn": 1.6, "Cr": 0.8, "Mo": 0.3, "B": 0.003},
            ),
            MaterialGrade(
                code="CU-ETP", name="Cu-ETP (CW004A)",
                category=MaterialCategory.COPPER_ALLOY,
                standards=["EN 13600"],
                equivalents=["C11000", "Electrolytic Copper"],
                density=8930.0, tensile_strength=220, yield_strength=70,
                elastic_modulus=120, k_offset=-0.02, elongation=35, hardness_brinell=55,
                thermal_conductivity=390, thermal_expansion=17.0,
                composition={"Cu": 99.90, "O": 0.04},
            ),
        ]

        for g in defaults:
            if g.code not in self.grades:
                self.grades[g.code] = g

        if not self.suppliers:
            self.suppliers["SUP-001"] = Supplier(
                id="SUP-001", name="Genel Celik Dagitim",
                type=SupplierType.DISTRIBUTOR,
                contact_person="Ahmet Yilmaz",
                phone="+90 212 555 01 01",
                email="satis@genelcelik.com.tr",
                address="Sanayi Mah. Celik Cad. No:10",
                city="Istanbul", country="Turkiye",
                payment_terms="30 gun vadeli",
                delivery_time_days=3,
                min_order_kg=500,
                rating=4.5,
                is_preferred=True,
            )
            self.suppliers["SUP-002"] = Supplier(
                id="SUP-002", name="Paslanmaz Celik Uzmani",
                type=SupplierType.STOCKIST,
                contact_person="Fatma Demir",
                phone="+90 216 555 02 02",
                email="info@paslanmazuzmani.com.tr",
                address="Tuzla OSB Mah. Paslanmaz Sk. No:5",
                city="Istanbul",
                payment_terms="15 gun vadeli",
                delivery_time_days=2,
                min_order_kg=200,
                rating=4.8,
                is_preferred=True,
            )
            self.suppliers["SUP-003"] = Supplier(
                id="SUP-003", name="Aluminyum Profil A.S.",
                type=SupplierType.MILL,
                contact_person="Mehmet Kaya",
                phone="+90 262 555 03 03",
                email="satis@aluminyumprofil.com.tr",
                address="Gebze OSB 5. Blok No:12",
                city="Kocaeli",
                payment_terms="30 gun vadeli",
                delivery_time_days=5,
                min_order_kg=1000,
                rating=4.3,
            )

        # Fiyat ornekleri
        self._seed_sample_prices()

    def _seed_sample_prices(self):
        """Ornek fiyatlari."""
        sample_prices = [
            PriceEntry(
                id="PRC-001", material_grade="S235JR",
                thickness_min=1.0, thickness_max=50.0,
                width_min=500, width_max=2000,
                supplier_id="SUP-001", price=85.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=500, delivery_time_days=3,
            ),
            PriceEntry(
                id="PRC-002", material_grade="S355J2",
                thickness_min=2.0, thickness_max=40.0,
                width_min=1000, width_max=2000,
                supplier_id="SUP-001", price=95.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=500, delivery_time_days=3,
            ),
            PriceEntry(
                id="PRC-003", material_grade="1.4301",
                thickness_min=0.5, thickness_max=20.0,
                width_min=500, width_max=1500,
                supplier_id="SUP-002", price=280.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=200, delivery_time_days=2,
            ),
            PriceEntry(
                id="PRC-004", material_grade="5754",
                thickness_min=0.5, thickness_max=10.0,
                width_min=1000, width_max=2000,
                supplier_id="SUP-003", price=165.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=1000, delivery_time_days=5,
            ),
            PriceEntry(
                id="PRC-005", material_grade="HARDOX450",
                thickness_min=3.0, thickness_max=80.0,
                width_min=1000, width_max=2000,
                supplier_id="SUP-001", price=210.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=500, delivery_time_days=7,
            ),
            PriceEntry(
                id="PRC-006", material_grade="1.4401",
                thickness_min=0.5, thickness_max=20.0,
                width_min=500, width_max=1500,
                supplier_id="SUP-002", price=320.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=200, delivery_time_days=2,
            ),
            PriceEntry(
                id="PRC-007", material_grade="6061",
                thickness_min=0.5, thickness_max=10.0,
                width_min=1000, width_max=2000,
                supplier_id="SUP-003", price=185.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=1000, delivery_time_days=5,
            ),
            PriceEntry(
                id="PRC-008", material_grade="CU-ETP",
                thickness_min=0.5, thickness_max=20.0,
                width_min=500, width_max=2000,
                supplier_id="SUP-001", price=380.0, unit=PriceUnit.KG,
                currency="TL", min_order_kg=500, delivery_time_days=7,
            ),
        ]

        for p in sample_prices:
            if p.id not in self.prices:
                self.prices[p.id] = p

    # ------------------------------------------------------------------
    # Grade islemleri
    # ------------------------------------------------------------------

    def add_grade(self, grade: MaterialGrade) -> MaterialGrade:
        self.grades[grade.code] = grade
        self.save()
        return grade

    def get_grade(self, code: str) -> Optional[MaterialGrade]:
        return self.grades.get(code)

    def update_grade(self, code: str, grade: MaterialGrade) -> Optional[MaterialGrade]:
        """Var olan malzeme nuansini gunceller; kod degisirse fiyatlar da tasinir."""
        if code not in self.grades:
            return None
        if grade.code != code:
            del self.grades[code]
            for p in self.prices.values():
                if p.material_grade == code:
                    p.material_grade = grade.code
            for s in self.stock.values():
                if s.material_grade == code:
                    s.material_grade = grade.code
        self.grades[grade.code] = grade
        self.save()
        return grade

    def remove_grade(self, code: str) -> bool:
        """Malzeme nuansini ve ona bagli fiyat kayitlarini siler."""
        if code not in self.grades:
            return False
        del self.grades[code]
        for pid in [k for k, p in self.prices.items() if p.material_grade == code]:
            del self.prices[pid]
        self.save()
        return True

    def get_all_grades(self) -> list[MaterialGrade]:
        return list(self.grades.values())

    def get_grades_by_category(self, category: MaterialCategory) -> list[MaterialGrade]:
        return [g for g in self.grades.values() if g.category == category]

    def search_grades(self, query: str) -> list[MaterialGrade]:
        q = query.lower()
        return [g for g in self.grades.values()
                if q in g.code.lower() or q in g.name.lower()
                or any(q in eq.lower() for eq in g.equivalents)]

    # ------------------------------------------------------------------
    # Supplier islemleri
    # ------------------------------------------------------------------

    def add_supplier(self, supplier: Supplier) -> Supplier:
        self.suppliers[supplier.id] = supplier
        self.save()
        return supplier

    def get_supplier(self, supplier_id: str) -> Optional[Supplier]:
        return self.suppliers.get(supplier_id)

    def get_all_suppliers(self) -> list[Supplier]:
        return list(self.suppliers.values())

    def get_preferred_suppliers(self) -> list[Supplier]:
        return [s for s in self.suppliers.values() if s.is_preferred]

    # ------------------------------------------------------------------
    # Price islemleri
    # ------------------------------------------------------------------

    def add_price(self, price: PriceEntry) -> PriceEntry:
        self.prices[price.id] = price
        self.save()
        return price

    def set_material_price(self, material_grade: str, price: float) -> Optional[PriceEntry]:
        """Malzemenin TL/kg fiyatini yazar; yoksa yeni fiyat kaydi acar."""
        if self.get_grade(material_grade) is None:
            return None
        mevcut = next((p for p in self.prices.values()
                       if p.material_grade == material_grade), None)
        if mevcut is not None:
            mevcut.price = float(price)
            mevcut.currency = "TL"
            mevcut.unit = PriceUnit.KG
            mevcut.thickness_min = 0.0
            mevcut.thickness_max = max(1000.0, mevcut.thickness_max)
            mevcut.width_min = 0.0
            mevcut.width_max = max(10000.0, mevcut.width_max)
            self.save()
            return mevcut
        entry = PriceEntry(
            id=f"PRC-{uuid.uuid4().hex[:6].upper()}",
            material_grade=material_grade,
            thickness_min=0.0, thickness_max=1000.0,
            width_min=0.0, width_max=10000.0,
            supplier_id="", price=float(price), unit=PriceUnit.KG,
            currency="TL", notes="Elle girildi",
        )
        return self.add_price(entry)

    def get_price(self, price_id: str) -> Optional[PriceEntry]:
        return self.prices.get(price_id)

    def get_prices_for_material(self, material_grade: str,
                                thickness: float = 0.0,
                                width: float = 0.0) -> list[PriceEntry]:
        """Malzeme icin uygun fiyatlari getir (kalinlik/genislik filtresi ile)."""
        results = []
        for p in self.prices.values():
            if p.material_grade != material_grade:
                continue
            if thickness > 0 and not (p.thickness_min <= thickness <= p.thickness_max):
                continue
            if width > 0 and not (p.width_min <= width <= p.width_max):
                continue
            results.append(p)
        return sorted(results, key=lambda x: x.price)

    def get_best_price(self, material_grade: str, thickness: float = 0.0,
                       width: float = 0.0) -> Optional[PriceEntry]:
        """En uygun fiyati getir."""
        prices = self.get_prices_for_material(material_grade, thickness, width)
        return prices[0] if prices else None

    # ------------------------------------------------------------------
    # Stock islemleri
    # ------------------------------------------------------------------

    def add_stock(self, item: StockItem) -> StockItem:
        self.stock[item.id] = item
        self.save()
        return item

    def get_stock(self, item_id: str) -> Optional[StockItem]:
        return self.stock.get(item_id)

    def get_available_stock(self, material_grade: str = "",
                            thickness: float = 0.0,
                            width: float = 0.0,
                            min_weight: float = 0.0) -> list[StockItem]:
        """Musait stoklari getir."""
        results = []
        for s in self.stock.values():
            if s.reserved:
                continue
            if material_grade and s.material_grade != material_grade:
                continue
            if thickness > 0 and abs(s.thickness - thickness) > 0.1:
                continue
            if width > 0 and abs(s.width - width) > 10.0:
                continue
            if s.weight_kg < min_weight:
                continue
            results.append(s)
        return results

    def reserve_stock(self, stock_id: str, job_id: str) -> bool:
        """Stok rezerve et."""
        item = self.stock.get(stock_id)
        if item and not item.reserved:
            item.reserved = True
            item.reserved_for = job_id
            self.save()
            return True
        return False

    def release_stock(self, stock_id: str) -> bool:
        """Rezerve kaldir."""
        item = self.stock.get(stock_id)
        if item and item.reserved:
            item.reserved = False
            item.reserved_for = ""
            self.save()
            return True
        return False

    # ------------------------------------------------------------------
    # Purchase Order
    # ------------------------------------------------------------------

    def create_purchase_order(self, supplier_id: str, items: list[dict]) -> PurchaseOrder:
        """Siparis olustur."""
        po = PurchaseOrder(
            id=f"PO-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}",
            supplier_id=supplier_id,
            items=items,
        )
        po.total_kg = sum(item.get("kg", 0) for item in items)
        po.total_cost = sum(item.get("kg", 0) * item.get("price", 0) for item in items)
        self.purchase_orders[po.id] = po
        self.save()
        return po

    def get_po(self, po_id: str) -> Optional[PurchaseOrder]:
        return self.purchase_orders.get(po_id)

    def update_po_status(self, po_id: str, status: str) -> bool:
        po = self.purchase_orders.get(po_id)
        if po:
            po.status = status
            self.save()
            return True
        return False

    # ------------------------------------------------------------------
    # Analiz / Raporlama
    # ------------------------------------------------------------------

    def price_history(self, material_grade: str, days: int = 365) -> list[PriceEntry]:
        """Fiyat gecmisi (simule - gercekte tarih filtresi)."""
        return self.get_prices_for_material(material_grade)

    def material_cost_comparison(self, material_grades: list[str],
                                 thickness: float = 3.0,
                                 width: float = 1000.0,
                                 length: float = 1000.0) -> list[dict]:
        """Malzeme maliyet karsilastirmasi."""
        results = []
        for grade in material_grades:
            g = self.get_grade(grade)
            if not g:
                continue
            price = self.get_best_price(grade, thickness, width)
            fallback = price is None
            if price is None:
                # Fiyat kaydi olmayan (ornegin yeni eklenen) malzeme de
                # karsilastirmada gorunsun; varsayilan fiyat kullanilir.
                unit_price = 85.0
                currency = "TL"
            else:
                unit_price = price.price
                currency = price.currency
            # Levha agirligi: hacim (m3) * yogunluk (kg/m3) = kg
            area = (width / 1000.0) * (length / 1000.0)
            volume = area * (thickness / 1000.0)
            weight = volume * g.density
            cost = weight * unit_price
            results.append({
                "grade": grade,
                "name": g.name,
                "price_per_kg": unit_price,
                "weight_kg": weight,
                "total_cost": cost,
                "currency": currency,
                "fallback_price": fallback,
            })
        return sorted(results, key=lambda x: x["total_cost"])

    def stock_value_report(self) -> dict:
        """Stok deger raporu."""
        total_value = 0.0
        total_weight = 0.0
        by_category = {}
        for item in self.stock.values():
            if item.reserved:
                continue
            value = item.weight_kg * item.purchase_price
            total_value += value
            total_weight += item.weight_kg
            cat = "unknown"
            grade = self.grades.get(item.material_grade)
            if grade:
                cat = grade.category.value
            by_category[cat] = by_category.get(cat, 0) + value
        return {
            "total_items": len(self.stock),
            "available_items": len([s for s in self.stock.values() if not s.reserved]),
            "total_weight_kg": total_weight,
            "total_value": total_value,
            "by_category": by_category,
        }


# ---------------------------------------------------------------------------
# Global ornek
# ---------------------------------------------------------------------------

_material_db: Optional[MaterialDatabase] = None


def get_material_database(path: Path = None) -> MaterialDatabase:
    global _material_db
    if '_material_db' not in globals() or _material_db is None:
        _material_db = MaterialDatabase(path)
    return _material_db