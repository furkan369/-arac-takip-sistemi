export default function Marka({ altBaslik = '' }) {
    return (
        <span className="marka">
            <span className="marka-ikon">
                <img src="/pwa-icon.png" alt="Kontrol Sende" />
            </span>
            <span>
                <span style={{ display: 'block', lineHeight: 1.1 }}>Kontrol Sende</span>
                {altBaslik && (
                    <small
                        style={{
                            display: 'block',
                            fontFamily: "'Inter', system-ui, sans-serif",
                            fontSize: 11.5,
                            fontWeight: 500,
                            color: '#9BB5C5',
                            marginTop: 2,
                            letterSpacing: 0,
                        }}
                    >
                        {altBaslik}
                    </small>
                )}
            </span>
        </span>
    )
}
