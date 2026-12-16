import time
from sqlalchemy import create_engine, MetaData
from sqlalchemy.exc import OperationalError

print("Veri aktarimi baslatiliyor...")

# Lokal MySQL deneme (arac_takip veya arac_takip_db)
local_db_name = "arac_takip"
local_engine = create_engine(f'mysql+pymysql://root:369furki2929@localhost:3306/{local_db_name}')

try:
    with local_engine.connect() as conn:
        print(f"Lokal veritabanina ({local_db_name}) baglanildi.")
except OperationalError:
    local_db_name = "arac_takip_db"
    local_engine = create_engine(f'mysql+pymysql://root:369furki2929@localhost:3306/{local_db_name}')
    with local_engine.connect() as conn:
        print(f"Lokal veritabanina ({local_db_name}) baglanildi.")

remote_url = "postgresql+psycopg2://arac_admin:iHOTUdLdiz0MqTuvixcnuYZS1RSFoGBy@dpg-d755n0shg0os73adc5hg-a.frankfurt-postgres.render.com/arac_takip_vpl3?sslmode=require"
remote_engine = create_engine(remote_url)

print("Uzak PostgreSQL veritabanina baglanti kuruluyor...")
try:
    with remote_engine.connect() as conn:
        print("Uzak sunucuya baglanildi.")
except Exception as e:
    print("Uzak sunucuya baglanirken hata:", e)
    exit(1)

metadata = MetaData()
metadata.reflect(bind=local_engine)

# Tablo siralari cok onemlidir, Foreign Key hatalarini onlemek icin ilk babalar sonra cocuklar eklenir.
tables_order = [
    'kullanicilar',
    'araclar',
    'bakimlar',
    'harcamalar',
    'yakit_takibi',
    'hatirlaticilar'
]

try:
    with local_engine.connect() as local_conn:
        with remote_engine.begin() as remote_conn: # remote_conn begin() ile transaction baslatir, bir sey ters giderse otomatik rollback yapar!
            for t_name in tables_order:
                if t_name in metadata.tables:
                    table = metadata.tables[t_name]
                    result = local_conn.execute(table.select())
                    rows = result.mappings().all()
                    
                    if rows:
                        print(f"--> {t_name} tablosundan {len(rows)} adet kayit uzak sunucuya kopyalaniyor...")
                        remote_conn.execute(table.insert(), [dict(row) for row in rows])
                    else:
                        print(f"--- {t_name} tablosu lokalde bos, atlandi.")
                else:
                    print(f"Uyari: {t_name} tablosu lokalde bulunamadi.")
    print("\n✅ BUTUN VERILER MUHTESEM BIR SEKILDE AKTARILDI!")
    print("Artik uzak sunucuda (Render) eski hesabinizla giris yapip test edebilirsiniz.")
except Exception as e:
    print("\n❌ Aktarim sirasinda hata olustu:", e)
