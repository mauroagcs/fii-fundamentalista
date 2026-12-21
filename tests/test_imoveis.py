from cvm_trimestral import local_resumido, participacao


def test_local_resumido():
    assert local_resumido("Rua Ambrósio Molina, 1090, São José dos Campos, SP") == "São José dos Campos/SP"
    assert local_resumido("Parque Duque, Duque de Caxias - RJ, 25085-009") == "Duque de Caxias/RJ"
    assert local_resumido("Avenida X, 1000, Sem Complemento, Centro, Vitória/ES, Brasil, 29010-935") == "Vitória/ES"
    assert local_resumido("Avenida Piracema, nº 155, Tamboré, Barueri") == "Barueri"
    assert local_resumido("Av. Brasil, 1.015 - Centro") is None
    assert local_resumido("Rodovia BR 153, Km 5,5") is None
    assert local_resumido(None) is None


def test_participacao():
    assert participacao("Shopping West Plaza - 30%", None) == 30
    assert participacao("SHOPPING PÁTIO BELÉM (24,7445%)", None) == 24.7445
    assert participacao("Edifício X", "O Fundo possui 51% do edificio comercial") == 51
    assert participacao("Edifício X", "Reajuste de 5% ao ano") is None
    assert participacao("Galpão", None) is None
