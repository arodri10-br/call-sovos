With addr as (Select /*+ INLINE */
                     ABAN8                                                                                        AddressNumber,
                     Trim(ABTAX)                                                                                  cnpj,
                     Trim(ALADDS)                                                                                 uf,
                     Substr(A3.DRDL02,1,3)                                                                        cdPais,
                     Decode(length(trim(ABTAX)),14,'S','N')                                                       pessoaJuridica,
                     Decode(Trim(ABAC30),'SSN','S','N')                                                           simplesNac,
                     Decode(AIBICC,'1','S','N')                                                                   contribuinteICMS,
                     Decode(Trim(ABAC30),'BPF','S','N')                                                           produtorRural,
                     Decode(AIBIST,'N','N','S')                                                                   contribuinteST,
                     Decode(AIBFIP,'1','S','N')                                                                   contribuinteIPI,
                     (Case When Trim(AIBMUN) is not null And AIBMUN <> 'ISENTO      '  then 'S' else 'N' End )    contribuinteISS,
                     ( Case When Trim(ABAC30) In ('SSN','BPF' ) Then 'N' else 'S' End )                           contribuintePIS,
                     ( Case When Trim(ABAC30) In ('SSN','BPF' ) Then 'N' else 'S' End )                           contribuinteCOFINS,
                     'N'                                                                                          ignoraSTSN,
                     Trim(A4.DRDL02)                                                                              cdMunicipio
              From Proddta.F0101 A0
              Inner Join Proddta.F76011 A1 On AIAN8 = ABAN8
              Inner Join Proddta.F0116 A2 On ALAN8 = ABAN8
              Inner Join Prodctl.F0005 A3 On A3.DRSY = '00' And A3.DRRT = 'CN' And A3.DRKY = lpad( ALCTR, 10, ' ' )
              Inner Join Prodctl.F0005 A4 On A4.DRSY = '5504' And A4.DRRT = 'MU' And A4.DRKY = lpad( Trim(ALCOUN), 10, ' ' )
             )
Select -- Melhorou pra 7 segundos : +LEADING(T1 T0) USE_NL(T0) USE_NL(F4101) USE_NL(T4) USE_NL(T5)
       SLBNNF,SLBSER,SLDCT,SLN001,SLB76AKEY, -- Chave da Nota Fiscal
       -- Dados do Emissor
       T5.UF                                "docfiscal.emitente.uf",
       T5.cnpj                              "docfiscal.emitente.cnpj",
       T5.produtorRural                     "docfiscal.emitente.produtorRural",
       Null                                 "docfiscal.emitente.cdAtividadeEconomica",
       T5.cdPais                            "docfiscal.emitente.cdPais",
       T5.simplesNac                        "docfiscal.emitente.simplesNac",
       Null                                 "docfiscal.emitente.naturezaJuridica",
       T5.cdMunicipio                       "docfiscal.emitente.cdMunicipio",
       -- Dados do Destinatario
       T4.UF                                "docfiscal.destinatario.uf",
       T4.simplesNac                        "docfiscal.destinatario.simplesNac",
       T4.cnpj                              "docfiscal.destinatario.cnpj",
       T4.simplesNac                        "docfiscal.destinatario.produtorRural",
       Null                                 "docfiscal.destinatario.cdAtividadeEconomica",
       T4.cdPais                            "docfiscal.destinatario.cdPais",
       T4.cdMunicipio                       "docfiscal.destinatario.cdMunicipio",
       Null                                 "docfiscal.destinatario.naturezaJuridica",
       Null                                 "docfiscal.destinatario.regTribDiferenciado",
       -- Dados do Item
       Trim(FDBCLF)                         "docfiscal.itensDocFiscal.prodItem.NCM",
       Null                                 "docfiscal.itensDocFiscal.prodItem.exNCM",
       Trim(FDBORI)                         "docfiscal.itensDocFiscal.prodItem.cdOrigem",
       Decode(Trim(IMSTKT),'M','S','N')     "docfiscal.itensDocFiscal.prodItem.fabricacao",
       'C'                                  "docfiscal.itensDocFiscal.prodItem.aplicacao", -- Fixo para testes de vendas
       Trim(FDDSC1)                         "docfiscal.itensDocFiscal.prodItem.descricao",
       Trim(FDLITM)                         "docfiscal.itensDocFiscal.prodItem.codigo",
       Null                                 "docfiscal.itensDocFiscal.prodItem.CEST",
       'M'                                  "docfiscal.itensDocFiscal.cdClassificacao", -- Fixo para testes de vendas de farelo
       FDUPRC/10000                         "docfiscal.itensDocFiscal.vlUnitario",
       FDAEXP/100                           "docfiscal.itensDocFiscal.vlTotal",
       Trim(FDUOM)                          "docfiscal.itensDocFiscal.unidade",
       FDUORG/1000                          "docfiscal.itensDocFiscal.qtItemDocFiscal",
       '002'                                "docfiscal.naturezaOperacao", -- Venda Confirmar o De/Para com Thais Pinheiro
       Decode(FDSHST, FDADDS, 'E','I')      "docfiscal.tipoOperacao",
       'TAX'                                "docfiscal.tpCalculo", -- Fixo para calculo, outro valor REC, para calculo de Valor a Recuperar
       'N'                                  "docfiscal.indConsumidorFinal", -- Fixo para Testes
       '4.00'                               "docfiscal.versaoNFe"
       , T0.*
From Proddta.F7611B T0
Inner Join Proddta.F76B12TE T1 On SLBNNF = FDBNNF And SLBSER = FDBSER And SLDCT = FDDCT And SLN001 = FDN001 And SLB76SACT = 'Y' -- NFe
--Inner Join Proddta.F557615B T2 On NOBNOP = FDBNOP And NOBSOP = FDBSOP -- CFOP
--Left Outer Join PRODDTA.F5576B11 T3 On NDBNNF = FDBNNF And NDBSER = FDBSER And NDDCT = FDDCT And NDN001 = FDN001 And NDUKID = FDUKID -- Pis/Cofins
Inner Join addr T4 On T4.AddressNumber = FDAN8
Inner Join addr T5 On T5.AddressNumber = FDAN8V
Inner Join Proddta.F4101 On IMITM = FDITM
Where 1 = 1
  --And FDISSU = fx_para_juliana('03072026','ddmmyyyy')
  --And FDDCT = 'NS'
  --And FDPDCT = 'VQ'
  --And FDMCU = '  0217110000'
  --And FDLITM = '09351'
  And FDBNNF = 561366 And FDBSER = '55' And FDN001 = 55752414 And FDDCT = 'NS'
